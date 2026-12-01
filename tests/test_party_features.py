import time

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from hutcam.app import create_app
from hutcam.storage import DEFAULTS, Store
from hutcam.video import VideoStyle


CONTROL = {'X-Hutcam-Control': '1'}


def camera_photo():
    image = np.full((720, 1280, 3), (100, 140, 180), dtype=np.uint8)
    cv2.putText(image, 'blink', (5, 52), cv2.FONT_HERSHEY_SIMPLEX, 1.8, (255, 255, 255), 4)
    return cv2.imencode('.jpg', image)[1].tobytes()


def decode(data):
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


def test_logo_is_replaced_in_pixels_without_cropping_or_changing_other_regions():
    raw = camera_photo()
    style = VideoStyle(DEFAULTS)
    output = decode(style.clean(raw))
    original = decode(raw)
    assert output.shape == original.shape
    assert output[3, 3].max() < 40
    assert np.abs(output[100:, 200:].astype(int) - original[100:, 200:].astype(int)).mean() < 2
    style.configure(DEFAULTS | {'hide_blink_logo': False})
    assert style.clean(raw) is raw
    style.configure(DEFAULTS | {'logo_width': 18, 'logo_height': 15})
    assert decode(style.clean(raw))[90, 200].max() < 40


def test_camera_photo_and_download_respect_current_logo_setting(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        p = client.app.state.party
        p.source = 'blink'
        p.bridge.status = 'live'
        p.bridge.frame = p.bridge.raw_frame = camera_photo()
        p.bridge.frame_at = time.monotonic()
        ident = client.post('/api/moments', headers=CONTROL).json()['id']
        photo = client.get(f'/api/moments/{ident}?download=true')
        assert photo.status_code == 200
        assert decode(photo.content)[3, 3].max() < 40
        assert 'attachment' in photo.headers['content-disposition']
        settings = client.get('/api/state').json()['settings'] | {'hide_blink_logo': False}
        assert client.put('/api/settings', json=settings, headers=CONTROL).status_code == 200
        ident = client.post('/api/moments', headers=CONTROL).json()['id']
        assert client.get(f'/api/moments/{ident}').content == p.bridge.raw_frame


def test_legacy_settings_get_logo_defaults_and_new_looks_persist(tmp_path):
    store = Store(tmp_path)
    store.save_settings({'graduate': 'Martin', 'subtitle': '', 'caption': '', 'effect': 'original', 'doctor_enabled': False})
    store.close()
    with TestClient(create_app(tmp_path)) as client:
        settings = client.get('/api/state').json()['settings']
        assert settings['hide_blink_logo'] is True
        for effect in ['night', 'dream', 'comic']:
            settings |= {'effect': effect}
            assert client.put('/api/settings', json=settings, headers=CONTROL).status_code == 200
        for change in [{'logo_width': 100}, {'logo_height': -1}, {'effect': 'unsupported'}]:
            assert client.put('/api/settings', json=settings | change, headers=CONTROL).status_code == 422
    with TestClient(create_app(tmp_path)) as client:
        assert client.get('/api/state').json()['settings']['effect'] == 'comic'


def test_party_tricks_share_timing_and_can_be_cleared(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        for action in ['applause', 'stamp', 'headline']:
            response = client.post(f'/api/party/{action}', headers=CONTROL)
            assert response.status_code == 200
            effect = response.json()['party_effect']
            assert effect['kind'] == action
            assert effect['ends_at'] - effect['at'] == 6
            assert client.get('/api/state').json()['party_effect'] == effect
        assert client.post('/api/party/effect-clear', headers=CONTROL).json()['party_effect'] is None
        assert client.post('/api/party/photobooth').status_code == 403


@pytest.mark.parametrize('change_source', [False, True])
def test_photobooth_counts_down_and_never_captures_a_changed_source(tmp_path, change_source):
    app = create_app(tmp_path)
    with TestClient(app) as client:
        response = client.post('/api/party/photobooth', headers=CONTROL)
        assert response.status_code == 200
        countdown = response.json()['photobooth']['ends_at']
        assert 0 < countdown - time.time() <= 3
        assert client.post('/api/party/photobooth', headers=CONTROL).status_code == 409
        if change_source:
            client.post('/api/source', json={'source': 'blink'}, headers=CONTROL)
        async def finish():
            await app.state.party.photo_task
        client.portal.call(finish)
        state = client.get('/api/state').json()
        if change_source:
            assert state['moments'] == []
            assert state['photobooth']['error']
        else:
            assert len(state['moments']) == 1
            assert state['photobooth']['flash_at']
            assert state['photobooth']['error'] is None


def test_photobooth_requires_live_camera_and_cancels_on_shutdown(tmp_path):
    app = create_app(tmp_path)
    with TestClient(app) as client:
        client.post('/api/source', json={'source': 'blink'}, headers=CONTROL)
        assert client.post('/api/party/photobooth', headers=CONTROL).status_code == 409
        client.post('/api/source', json={'source': 'demo'}, headers=CONTROL)
        client.post('/api/party/photobooth', headers=CONTROL)
        task = app.state.party.photo_task
    assert task.cancelled()
