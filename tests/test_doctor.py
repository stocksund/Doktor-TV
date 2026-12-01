import asyncio
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from hutcam.app import create_app
from hutcam.doctor import DoctorOverlay, DetectionError

FACE = Path(__file__).parent / 'fixtures' / 'face.png'
CONTROL = {'X-Hutcam-Control': '1'}


def test_real_yunet_detects_each_face_and_draws_doctor_boxes():
    detector = DoctorOverlay()
    source = cv2.imread(str(FACE))
    pair = np.concatenate([source, source], axis=1)
    _, encoded = cv2.imencode('.png', pair)
    output, boxes = detector.preview(encoded.tobytes())
    assert len(boxes) == 2
    assert all(0 <= x1 < x2 < 1024 and 0 <= y1 < y2 < 512 for x1, y1, x2, y2 in boxes)
    annotated = cv2.imdecode(np.frombuffer(output, np.uint8), cv2.IMREAD_COLOR)
    # The stroke is green, at the face's actual original-resolution coordinate.
    x1, y1, x2, y2 = boxes[0]
    b, g, r = annotated[(y1 + y2) // 2, x1].astype(int)
    assert g > r + 30 and g > b + 40
    assert detector.enabled is False  # Photo tests do not turn on the live effect.


def test_disabled_is_passthrough_and_blank_image_has_no_fake_faces():
    detector = DoctorOverlay()
    raw = FACE.read_bytes()
    assert detector.annotate(raw) is raw
    _, blank = cv2.imencode('.png', np.zeros((240, 320, 3), dtype=np.uint8))
    _, boxes = detector.preview(blank.tobytes())
    assert boxes == []


def test_missing_or_corrupt_model_never_enables_effect(tmp_path):
    detector = DoctorOverlay(tmp_path / 'missing.onnx')
    with pytest.raises(DetectionError, match='fehlt'):
        detector.configure(True)
    assert detector.enabled is False
    model = tmp_path / 'corrupt.onnx'
    model.write_bytes(b'not a model')
    with pytest.raises(DetectionError, match='beschädigt'):
        DoctorOverlay(model).configure(True)


def test_failure_preserves_video_and_can_be_disabled(monkeypatch):
    detector = DoctorOverlay()
    detector.configure(True)
    monkeypatch.setattr(detector, '_analyze', lambda data: (_ for _ in ()).throw(RuntimeError()))
    raw = FACE.read_bytes()
    assert detector.annotate(raw) == raw
    assert detector.error
    detector.configure(False)
    assert detector.error is None
    assert detector.annotate(raw) == raw


def test_toggle_persists_and_preview_does_not_store_photo(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        state = client.get('/api/state').json()
        assert state['doctor']['available']
        settings = state['settings'] | {'doctor_enabled': True}
        response = client.put('/api/settings', json=settings, headers=CONTROL)
        assert response.status_code == 200
        assert response.json()['doctor']['enabled'] is True
        before = list(tmp_path.rglob('*'))
        response = client.post('/api/doctor/preview', content=FACE.read_bytes(), headers=CONTROL | {'Content-Type': 'image/png'})
        assert response.status_code == 200
        assert int(response.headers['x-doctor-faces']) == 1
        assert response.headers['content-type'] == 'image/jpeg'
        assert response.headers['cache-control'] == 'no-store'
        assert before == list(tmp_path.rglob('*'))
        assert client.get('/api/state').json()['moments'] == []
    with TestClient(create_app(tmp_path)) as client:
        assert client.get('/api/state').json()['settings']['doctor_enabled'] is True
        assert client.get('/api/state').json()['doctor']['enabled'] is True


def test_preview_validates_files_and_requires_local_control(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        assert client.post('/api/doctor/preview', content=b'invalid', headers={'Content-Type': 'image/png'}).status_code == 403
        assert client.post('/api/doctor/preview', content=b'invalid', headers=CONTROL | {'Content-Type': 'text/plain'}).status_code == 415
        assert client.post('/api/doctor/preview', content=b'invalid', headers=CONTROL | {'Content-Type': 'image/png'}).status_code == 409
        assert client.post('/api/doctor/preview', content=b'x' * 8_000_001, headers=CONTROL | {'Content-Type': 'image/png'}).status_code == 413
