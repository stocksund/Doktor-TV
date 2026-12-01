import asyncio
import time
from unittest.mock import AsyncMock, Mock

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from hutcam.app import create_app
from hutcam.autophoto import AutoPhoto


CONTROL = {'X-Hutcam-Control': '1'}


async def wait_until(predicate):
    async with asyncio.timeout(3):
        while not predicate():
            await asyncio.sleep(0.005)


@pytest.fixture
def fast_timer(monkeypatch):
    # Keep the public API in minutes; only accelerate the server's clock conversion.
    monkeypatch.setattr('hutcam.autophoto.SECONDS_PER_MINUTE', 0.08)
    monkeypatch.setattr('hutcam.autophoto.RETRY_SECONDS', 0.01)


def live_camera(p, *, stale=False):
    photo = np.full((240, 320, 3), 180, dtype=np.uint8)
    encoded = cv2.imencode('.jpg', photo)[1].tobytes()
    p.source = 'blink'
    p.bridge.status = 'live'
    p.bridge.frame = p.bridge.raw_frame = encoded
    p.bridge.frame_at = time.monotonic() - (20 if stale else 0)


def save(client, **changes):
    settings = client.get('/api/state').json()['settings'] | changes
    response = client.put('/api/settings', json=settings, headers=CONTROL)
    assert response.status_code == 200
    return response.json()


def test_interval_validation_and_enabled_setting_survive_restart(tmp_path, fast_timer):
    with TestClient(create_app(tmp_path)) as client:
        settings = client.get('/api/state').json()['settings']
        assert settings['auto_photo_enabled'] is False
        assert settings['auto_photo_minutes'] == 5
        for invalid in [0, 61, 1.5, 'invalid']:
            assert client.put('/api/settings', json=settings | {'auto_photo_minutes': invalid}, headers=CONTROL).status_code == 422
        save(client, auto_photo_enabled=True, auto_photo_minutes=7)
    with TestClient(create_app(tmp_path)) as client:
        state = client.get('/api/state').json()
        assert state['settings']['auto_photo_enabled'] is True
        assert state['settings']['auto_photo_minutes'] == 7
        assert state['auto_photo']['next_at'] > time.time()
        assert state['moments'] == []


def test_auto_photos_repeat_without_browser_and_stop_when_disabled(tmp_path, fast_timer):
    app = create_app(tmp_path)
    with TestClient(app) as client:
        p = app.state.party
        live_camera(p)
        save(client, auto_photo_enabled=True, auto_photo_minutes=1)
        async def two_photos():
            await wait_until(lambda: len(p.store.moments()) >= 2)
        client.portal.call(two_photos)
        worker = p.auto_photo.task
        save(client, auto_photo_enabled=False)
        assert worker.cancelled()
        state = client.get('/api/state').json()
        assert state['auto_photo']['next_at'] is None
        assert state['auto_photo']['last_at']
        count = len(state['moments'])
        async def no_more():
            await asyncio.sleep(0.2)
            assert len(p.store.moments()) == count
        client.portal.call(no_more)
        jpeg = client.get('/api/moments/' + state['moments'][0]['id']).content
        image = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
        assert image[3, 3].max() < 40  # The Doktor TV patch is also in automatic photos.


def test_automatic_effect_photos_render_without_open_browser(tmp_path, fast_timer):
    with TestClient(create_app(tmp_path)) as client:
        p = client.app.state.party
        live_camera(p)
        p.photo_renderer.render = AsyncMock(return_value=b'effect-jpeg')
        save(client, photo_mode='effects', frame='lab', auto_photo_enabled=True, auto_photo_minutes=1)
        async def captured():
            await wait_until(lambda: bool(p.store.moments()))
        client.portal.call(captured)
        save(client, auto_photo_enabled=False)
        photo = client.get('/api/state').json()['moments'][0]
        assert photo['mode'] == 'effects' and photo['ext'] == 'jpg'
        assert p.photo_renderer.render.await_args.args[0]['settings']['frame'] == 'lab'


@pytest.mark.parametrize('stale', [False, True])
def test_demo_and_stale_frames_wait_for_one_fresh_camera_photo(tmp_path, fast_timer, stale):
    app = create_app(tmp_path)
    with TestClient(app) as client:
        p = app.state.party
        if stale:
            live_camera(p, stale=True)
        save(client, auto_photo_enabled=True, auto_photo_minutes=1)
        async def waiting():
            await wait_until(lambda: p.auto_photo.message is not None)
            assert 'Livebild' in p.auto_photo.message
            assert p.store.moments() == []
            await asyncio.sleep(0.15)  # Missed intervals must not accumulate photos.
            live_camera(p)
            await wait_until(lambda: p.auto_photo.last_at is not None)
            assert len(p.store.moments()) == 1
        client.portal.call(waiting)


def test_full_gallery_pauses_and_resumes_after_deleting_a_photo(tmp_path, fast_timer):
    app = create_app(tmp_path)
    with TestClient(app) as client:
        p = app.state.party
        async def fill():
            live_camera(p)
            for _ in range(100):
                p.store.add_moment(b'<svg/>', 'svg', 'demo')
        client.portal.call(fill)
        save(client, auto_photo_enabled=True, auto_photo_minutes=1)
        async def paused():
            await wait_until(lambda: p.auto_photo.message is not None)
            assert 'Galerie voll' in p.auto_photo.message
            assert len(p.store.moments()) == 100
        client.portal.call(paused)
        before = client.get('/api/state').json()['moments']
        assert client.delete('/api/moments/' + before[0]['id'], headers=CONTROL).status_code == 200
        async def resumed():
            await wait_until(lambda: p.auto_photo.last_at is not None)
            assert len(p.store.moments()) == 100
        client.portal.call(resumed)


def test_unrelated_settings_keep_deadline_and_interval_change_restarts_it(tmp_path, fast_timer):
    app = create_app(tmp_path)
    with TestClient(app) as client:
        p = app.state.party
        save(client, auto_photo_enabled=True, auto_photo_minutes=60)
        worker, deadline = p.auto_photo.task, p.auto_photo.next_at
        save(client, caption='Doktor TV')
        assert p.auto_photo.task is worker
        assert p.auto_photo.next_at == deadline
        state = save(client, auto_photo_minutes=30)
        assert worker.cancelled()
        assert p.auto_photo.task is not worker
        assert state['auto_photo']['next_at'] < deadline
        worker = p.auto_photo.task
    assert worker.cancelled()


def test_automatic_photo_waits_until_photobooth_has_finished(tmp_path, fast_timer):
    app = create_app(tmp_path)
    with TestClient(app) as client:
        p = app.state.party
        live_camera(p)
        assert client.post('/api/party/photobooth', headers=CONTROL).status_code == 200
        save(client, auto_photo_enabled=True, auto_photo_minutes=1)
        async def finish():
            await wait_until(lambda: p.auto_photo.message is not None)
            assert 'Fotobox' in p.auto_photo.message
            assert p.auto_photo.last_at is None
            assert p.store.moments() == []
            await p.photo_task
            await wait_until(lambda: p.auto_photo.last_at is not None)
            assert len(p.store.moments()) == 2
            assert p.auto_photo.last_at >= p.photobooth['flash_at']
        client.portal.call(finish)


def test_disabling_cancels_an_inflight_capture(fast_timer):
    async def run():
        completed = []
        started = asyncio.Event()
        async def pending_capture():
            started.set()
            await asyncio.Event().wait()
            completed.append(True)
        timer = AutoPhoto(pending_capture, lambda: None, Mock())
        await timer.configure(True, 1)
        await asyncio.wait_for(started.wait(), 1)
        worker = timer.task
        await timer.configure(False, 1)
        assert worker.cancelled()
        assert completed == []
        assert timer.next_at is None
    asyncio.run(run())


def test_capture_failures_do_not_leak_upstream_details_or_kill_timer(fast_timer):
    async def run():
        capture = AsyncMock(side_effect=RuntimeError('private-token'))
        timer = AutoPhoto(capture, lambda: None, Mock())
        await timer.configure(True, 1)
        await wait_until(lambda: capture.await_count >= 2)
        assert timer.message and 'private-token' not in timer.message
        assert not timer.task.done()
        await timer.close()
    asyncio.run(run())


def test_concurrent_reconfiguration_never_leaves_two_workers():
    async def run():
        running = set()
        cleanup_started = asyncio.Event()
        release_cleanup = asyncio.Event()
        original = None

        async def worker():
            task = asyncio.current_task()
            running.add(task)
            try:
                await asyncio.Event().wait()
            finally:
                if task is original:
                    cleanup_started.set()
                    # A renderer can still be releasing its browser after cancellation.
                    while not release_cleanup.is_set():
                        try:
                            await release_cleanup.wait()
                        except asyncio.CancelledError:
                            pass
                running.discard(task)

        timer = AutoPhoto(AsyncMock(), lambda: None, Mock())
        timer._run = worker
        await timer.configure(True, 1)
        original = timer.task
        await asyncio.sleep(0)
        first = asyncio.create_task(timer.configure(True, 2))
        await cleanup_started.wait()
        second = asyncio.create_task(timer.configure(True, 3))
        await asyncio.sleep(0)
        release_cleanup.set()
        try:
            await asyncio.gather(first, second)
            await asyncio.sleep(0)
            assert timer.config == (True, 3)
            assert running == {timer.task}
            await timer.close()
            assert running == set()
        finally:
            for task in tuple(running):
                task.cancel()
            await asyncio.gather(*running, return_exceptions=True)
    asyncio.run(run())
