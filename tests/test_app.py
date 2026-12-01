import asyncio
import json
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import httpx
from fastapi.testclient import TestClient

from hutcam.app import create_app
from hutcam.blink import BlinkBridge, CameraError
from blinkpy.auth import BlinkTwoFARequiredError


CONTROL = {"X-Hutcam-Control": "1"}


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        yield client


def test_party_settings_persist_without_credentials(tmp_path):
    app = create_app(tmp_path)
    with TestClient(app) as client:
        state = client.get('/api/state').json()
        assert state['source'] == 'demo'
        settings = state['settings'] | {'graduate': 'Martin', 'show_identity': True, 'caption': '<img src=x onerror=alert(1)>', 'effect': 'retro', 'frame': 'graduation'}
        response = client.put('/api/settings', json=settings, headers=CONTROL)
        assert response.status_code == 200
        assert response.json()['settings'] == settings
        assert client.post('/api/party/start', headers=CONTROL).status_code == 200
        started = client.get('/api/state').json()['started']
        assert client.post('/api/party/start', headers=CONTROL).json()['started'] == started
    with TestClient(create_app(tmp_path)) as client:
        assert client.get('/api/state').json()['settings'] == settings
        assert client.get('/api/state').json()['camera']['auth'] == 'disconnected'


def test_partial_settings_preserve_changes_from_other_windows(client):
    original = client.get('/api/state').json()['settings']
    assert client.patch('/api/settings', json={'effect': 'mono'}, headers=CONTROL).status_code == 200
    result = client.patch('/api/settings', json={'frame': 'lab'}, headers=CONTROL)
    assert result.status_code == 200
    assert result.json()['settings'] == original | {'effect': 'mono', 'frame': 'lab'}
    for invalid in [{'effect': None}, {'auto_photo_minutes': 0}, {'unknown': 'private-value'}]:
        response = client.patch('/api/settings', json=invalid, headers=CONTROL)
        assert response.status_code == 422
        assert 'private-value' not in response.text
    assert client.patch('/api/settings', json={'frame': 'disco'}).status_code == 403
    assert client.get('/api/state').json()['settings']['frame'] == 'lab'


@pytest.mark.parametrize('method', ['PUT', 'PATCH'])
def test_concurrent_settings_keep_saved_and_running_timer_consistent(client, monkeypatch, method):
    p = client.app.state.party
    initial = client.get('/api/state').json()['settings']

    async def run():
        started = asyncio.Event()
        release = asyncio.Event()
        configure = p.auto_photo.configure

        async def slow_configure(enabled, minutes):
            if minutes == 2:
                started.set()
                await release.wait()
            await configure(enabled, minutes)

        monkeypatch.setattr(p.auto_photo, 'configure', slow_configure)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=client.app), base_url='http://testserver') as browser:
            body = initial if method == 'PUT' else {}
            second = None
            first = asyncio.create_task(browser.request(method, '/api/settings', json=body | {'auto_photo_minutes': 2}, headers=CONTROL))
            try:
                await asyncio.wait_for(started.wait(), 2)
                second = asyncio.create_task(browser.request(method, '/api/settings', json=body | {'auto_photo_minutes': 3}, headers=CONTROL))
                # The second request must not overtake the first timer update.
                await asyncio.sleep(0.03)
                assert not second.done()
            finally:
                release.set()
                responses = await asyncio.gather(first, *([second] if second is not None else []))
            assert all(response.status_code == 200 for response in responses)
            assert p.store.settings()['auto_photo_minutes'] == p.auto_photo.config[1] == 3
    client.portal.call(run)


def test_request_protection_and_validation_do_not_echo_secrets(client):
    assert client.post('/api/party/confetti').status_code == 403
    assert client.post('/api/party/confetti', headers=CONTROL | {'Origin': 'https://evil.example'}).status_code == 403
    assert client.get('/api/state', headers={'Host': 'evil.example'}).status_code == 400
    response = client.post('/api/blink/login', json={'username': 'a', 'password': 'private-test-value'}, headers=CONTROL)
    assert response.status_code == 422
    assert 'private-test-value' not in response.text
    assert client.get('/api/state').headers['cache-control'] == 'no-store'
    assert 'frame-ancestors' in client.get('/').headers['content-security-policy']


def test_challenges_have_shared_server_timer_and_clear(client):
    assert client.post('/api/party/challenge-start', headers=CONTROL).status_code == 409
    first = client.post('/api/party/challenge', headers=CONTROL).json()['challenge']
    second = client.post('/api/party/challenge', headers=CONTROL).json()['challenge']
    assert first['title'] != second['title']
    state = client.post('/api/party/challenge-start', headers=CONTROL).json()
    assert state['challenge_end'] > time.time()
    cleared = client.post('/api/party/challenge-clear', headers=CONTROL).json()
    assert cleared['challenge'] is None
    assert client.post('/api/party/unknown', headers=CONTROL).status_code == 404


def test_audio_requires_live_camera_and_has_streaming_headers(client):
    assert client.get('/api/audio.mp3').status_code == 409
    p = client.app.state.party
    p.source = 'blink'
    p.bridge.status = 'live'
    assert client.get('/api/audio.mp3').status_code == 409
    p.bridge.audio.source = 'tcp://127.0.0.1:1'
    async def sample():
        yield b'test-mp3'
    p.bridge.audio.stream = sample
    response = client.get('/api/audio.mp3')
    assert response.content == b'test-mp3'
    assert response.headers['content-type'] == 'audio/mpeg'
    assert response.headers['cache-control'] == 'no-store'
    assert response.headers['accept-ranges'] == 'none'
    assert "media-src 'self'" in response.headers['content-security-policy']


def test_snapshot_download_delete_and_missing_live_frame(client):
    ident = client.post('/api/moments', headers=CONTROL).json()['id']
    state = client.get('/api/state').json()
    assert state['moments'][0]['source'] == 'demo'
    assert '<svg' in client.get(f'/api/moments/{ident}').text
    assert 'attachment' in client.get(f'/api/moments/{ident}?download=true').headers['content-disposition']
    assert client.delete(f'/api/moments/{ident}', headers=CONTROL).status_code == 200
    assert client.get(f'/api/moments/{ident}').status_code == 404
    client.post('/api/source', json={'source': 'blink'}, headers=CONTROL)
    assert client.post('/api/moments', headers=CONTROL).status_code == 409
    assert client.post('/api/stream/start', headers=CONTROL).status_code == 409
    assert client.get('/api/stream.mjpeg').status_code == 409


def test_snapshot_never_saves_stale_camera_frame(client):
    p = client.app.state.party
    settings = client.get('/api/state').json()['settings'] | {'hide_blink_logo': False}
    assert client.put('/api/settings', json=settings, headers=CONTROL).status_code == 200
    p.source = 'blink'
    p.bridge.status = 'live'
    p.bridge.frame = b'\xff\xd8test\xff\xd9'
    p.bridge.frame_at = time.monotonic() - 20
    assert client.post('/api/moments', headers=CONTROL).status_code == 409
    p.bridge.frame_at = time.monotonic()
    ident = client.post('/api/moments', headers=CONTROL).json()['id']
    assert client.get(f'/api/moments/{ident}').content == p.bridge.frame


def test_blink_oauth_two_factor_flow_and_cleanup(monkeypatch):
    fake = SimpleNamespace(start=AsyncMock(side_effect=BlinkTwoFARequiredError),
                           send_2fa_code=AsyncMock(return_value=True), cameras={})
    monkeypatch.setattr('hutcam.blink.Blink', lambda **kwargs: fake)
    async def run():
        bridge = BlinkBridge(lambda: None)
        await bridge.connect('fake@example.test', 'test-password')
        assert bridge.auth_state == 'two_factor'
        assert 'password' not in json.dumps(bridge.public())
        await bridge.verify('123456')
        fake.send_2fa_code.assert_awaited_once_with('123456')
        assert bridge.auth_state == 'connected'
        session = bridge.session
        await bridge.disconnect()
        assert session.closed
        assert bridge.blink is None
    asyncio.run(run())


def test_failed_blink_login_releases_http_session(monkeypatch):
    fake = SimpleNamespace(start=AsyncMock(return_value=False), cameras={})
    monkeypatch.setattr('hutcam.blink.Blink', lambda **kwargs: fake)
    async def run():
        bridge = BlinkBridge(lambda: None)
        with pytest.raises(CameraError):
            await bridge.connect('fake@example.test', 'test-password')
        assert bridge.session is None
        assert bridge.auth_state == 'disconnected'
    asyncio.run(run())


def test_blink_selection_and_shared_stream_task():
    async def run():
        bridge = BlinkBridge(lambda: None)
        bridge.auth_state = 'connected'
        bridge.blink = SimpleNamespace(cameras={'Hut': SimpleNamespace()})
        bridge._run = AsyncMock(side_effect=lambda: asyncio.sleep(60))
        # A real waiting coroutine allows two start requests to share one task.
        async def wait_forever():
            await asyncio.Event().wait()
        bridge._run = wait_forever
        with pytest.raises(CameraError):
            await bridge.select('not-connected')
        await bridge.select('Hut')
        await bridge.start()
        task = bridge.task
        await bridge.start()
        assert bridge.task is task
        await bridge.stop()
        assert task.cancelled()
        assert bridge.task is None
    asyncio.run(run())


def test_reconnect_stops_after_three_failures(monkeypatch):
    async def run():
        bridge = BlinkBridge(lambda: None)
        bridge._session = AsyncMock(side_effect=RuntimeError('synthetic failure'))
        # Advance the monotonic clock so the test needs no real cooldown waits.
        ticks = iter(range(100, 20000, 100))
        monkeypatch.setattr('hutcam.blink.time.monotonic', lambda: next(ticks))
        await bridge._run()
        assert bridge._session.await_count == 3
        assert bridge.status == 'error'
    asyncio.run(run())
