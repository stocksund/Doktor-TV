import asyncio
import sqlite3
import time
from pathlib import Path
from unittest.mock import AsyncMock

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from hutcam.app import create_app
from hutcam.photos import PhotoRenderError
from hutcam.storage import Store

CONTROL = {'X-Hutcam-Control': '1'}


def test_legacy_gallery_migrates_without_changing_originals(tmp_path):
    database = sqlite3.connect(tmp_path / 'party.sqlite3')
    database.execute('CREATE TABLE moments (id TEXT PRIMARY KEY, created TEXT, name TEXT, ext TEXT, source TEXT)')
    database.execute("INSERT INTO moments VALUES ('old', '2026-01-01', 'Martin', 'jpg', 'blink')")
    database.commit()
    database.close()
    store = Store(tmp_path)
    assert store.moments()[0]['mode'] == 'original'
    assert store.moments()[0]['id'] == 'old'
    assert store.settings()['photo_mode'] == 'original'
    store.close()


def test_mode_validation_persistence_and_effect_metadata(tmp_path):
    app = create_app(tmp_path)
    with TestClient(app) as client:
        settings = client.get('/api/state').json()['settings']
        assert client.put('/api/settings', json=settings | {'photo_mode': 'invalid'}, headers=CONTROL).status_code == 422
        settings |= {'photo_mode': 'effects', 'frame': 'disco', 'caption': 'Grüße <b>Doktor</b>'}
        client.put('/api/settings', json=settings, headers=CONTROL)
        p = app.state.party
        p.photo_renderer.render = AsyncMock(return_value=b'jpeg-effect-result')
        ident = client.post('/api/moments', headers=CONTROL).json()['id']
        p.photo_renderer.render.assert_awaited_once()
        scene, image = p.photo_renderer.render.await_args.args
        assert scene['settings'] == settings and image is None
        assert client.get('/api/moments/' + ident).content == b'jpeg-effect-result'
        metadata = client.get('/api/state').json()['moments'][0]
        assert metadata['mode'] == 'effects' and metadata['ext'] == 'jpg' and metadata['source'] == 'demo'
    with TestClient(create_app(tmp_path)) as client:
        assert client.get('/api/state').json()['settings']['photo_mode'] == 'effects'
        assert client.get('/api/state').json()['moments'][0]['mode'] == 'effects'


def test_renderer_failure_does_not_silently_save_an_original(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        p = client.app.state.party
        settings = client.get('/api/state').json()['settings'] | {'photo_mode': 'effects'}
        client.put('/api/settings', json=settings, headers=CONTROL)
        p.photo_renderer.render = AsyncMock(side_effect=PhotoRenderError('Effektfoto fehlgeschlagen.'))
        response = client.post('/api/moments', headers=CONTROL)
        assert response.status_code == 409
        assert client.get('/api/state').json()['moments'] == []
        client.post('/api/party/photobooth', headers=CONTROL)
        async def finish():
            await p.photo_task
        client.portal.call(finish)
        assert p.photobooth['error'] == 'Effektfoto fehlgeschlagen.'
        assert client.get('/api/state').json()['moments'] == []


def test_camera_effect_photo_includes_face_boxes_but_original_does_not(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        p = client.app.state.party
        raw = cv2.imencode('.jpg', cv2.imread(str(Path(__file__).parent / 'fixtures/face.png')))[1].tobytes()
        p.source = 'blink'
        p.bridge.status = 'live'
        p.bridge.frame = p.bridge.raw_frame = raw
        p.bridge.frame_at = time.monotonic()
        settings = client.get('/api/state').json()['settings'] | {'photo_mode': 'effects', 'doctor_enabled': True, 'hide_blink_logo': False}
        client.put('/api/settings', json=settings, headers=CONTROL)
        p.photo_renderer.render = AsyncMock(return_value=b'composed-jpeg')
        assert client.post('/api/moments', headers=CONTROL).status_code == 200
        _, prepared = p.photo_renderer.render.await_args.args
        image = cv2.imdecode(np.frombuffer(prepared, np.uint8), cv2.IMREAD_COLOR).astype(int)
        assert np.count_nonzero((image[:, :, 1] > image[:, :, 2] + 25) & (image[:, :, 1] > image[:, :, 0] + 40)) > 500
        client.put('/api/settings', json=settings | {'photo_mode': 'original'}, headers=CONTROL)
        p.bridge.frame_at = time.monotonic()
        ident = client.post('/api/moments', headers=CONTROL).json()['id']
        assert client.get('/api/moments/' + ident).content == raw
        assert p.photo_renderer.render.await_count == 1


def test_storage_failure_is_reported_and_photobooth_can_be_used_again(tmp_path, monkeypatch):
    with TestClient(create_app(tmp_path)) as client:
        p = client.app.state.party
        add = p.store.add_moment

        def failed_write(*args, **kwargs):
            raise OSError('private-system-path')

        monkeypatch.setattr(p.store, 'add_moment', failed_write)
        response = client.post('/api/moments', headers=CONTROL)
        assert response.status_code == 409
        assert 'private-system-path' not in response.text
        assert client.post('/api/party/photobooth', headers=CONTROL).status_code == 200

        async def finish():
            await p.photo_task
        client.portal.call(finish)
        photo = client.get('/api/state').json()['photobooth']
        assert photo['ends_at'] is None
        assert not photo.get('capturing')
        assert photo['error'] and 'private-system-path' not in photo['error']
        monkeypatch.setattr(p.store, 'add_moment', add)
        assert client.post('/api/moments', headers=CONTROL).status_code == 200
