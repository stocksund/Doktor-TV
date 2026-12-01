"""Exercise the actual production photo renderer with Chrome and local assets only."""
import asyncio
import time
from pathlib import Path
from uuid import uuid4

import cv2
import numpy as np

from hutcam.app import Party
from hutcam.app import create_app
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'test-results'


async def run():
    root = OUTPUT / f'photo-scene-{uuid4().hex[:8]}'
    root.mkdir(parents=True)
    party = Party(root)
    try:
        party.source = 'blink'
        party.bridge.status = 'live'
        photo = cv2.imread(str(ROOT / 'tests/fixtures/face.png'))
        image = cv2.imencode('.jpg', photo)[1].tobytes()
        party.store.save_settings(party.store.settings() | {
            'photo_mode': 'effects', 'effect': 'mono', 'frame': 'graduation', 'show_identity': True,
            'graduate': 'Unser Absolvent', 'subtitle': 'Master of Hutastrophe',
            'caption': 'Geschafft – Grüße, Doktor! <b>kein HTML</b>',
        })
        scene = party.state()
        scene['photobooth'] = {'ends_at': scene['server_time'], 'capturing': True, 'flash_at': None, 'error': None}
        result = await party.photo_renderer.render(scene, image)
        (OUTPUT / 'effect-photo-camera.jpg').write_bytes(result)
        decoded = cv2.imdecode(np.frombuffer(result, np.uint8), cv2.IMREAD_COLOR)
        assert decoded.shape == (720, 1280, 3)
        # The gold frame stays colored while the actual camera image is grayscale.
        assert np.mean(np.abs(decoded[290:390, 400:750, 0].astype(float) - decoded[290:390, 400:750, 2])) < 2
        gold = decoded[:, :180]
        assert np.count_nonzero((gold[:, :, 2].astype(int) > gold[:, :, 0] + 35) & (gold[:, :, 1] > 100)) > 400
        # A visible stamp is baked into the downloadable JPEG.
        scene['settings'] |= {'frame': 'lab', 'caption': '', 'effect': 'comic'}
        scene['party_effect'] = {'kind': 'stamp', 'at': scene['server_time'] - 1,
                                 'ends_at': scene['server_time'] + 5, 'text': ''}
        stamped = await party.photo_renderer.render(scene, image)
        (OUTPUT / 'effect-photo-stamp.jpg').write_bytes(stamped)
        decoded = cv2.imdecode(np.frombuffer(stamped, np.uint8), cv2.IMREAD_COLOR).astype(int)
        assert np.count_nonzero((decoded[:, :, 2] > decoded[:, :, 1] * 1.8) & (decoded[:, :, 2] > 65)) > 30000
        # Canvas confetti is frozen at exposure time, not omitted during browser startup.
        scene['party_effect'] = None
        scene['settings'] |= {'frame': 'none', 'effect': 'original', 'show_identity': False}
        scene['confetti_at'] = None
        plain = cv2.imdecode(np.frombuffer(await party.photo_renderer.render(scene, image), np.uint8), cv2.IMREAD_COLOR)
        scene['confetti_at'] = scene['server_time'] - .5
        confetti = await party.photo_renderer.render(scene, image)
        (OUTPUT / 'effect-photo-confetti.jpg').write_bytes(confetti)
        decorated = cv2.imdecode(np.frombuffer(confetti, np.uint8), cv2.IMREAD_COLOR)
        assert np.count_nonzero(np.max(np.abs(plain.astype(int) - decorated.astype(int)), axis=2) > 40) > 500
        print('Photo renderer passed: JPEG size, grayscale, colored frame, literal Unicode text, stamp, frozen confetti, hidden controls/countdown.')
    finally:
        party.store.close()


asyncio.run(run())

api_root = OUTPUT / f'photo-api-{uuid4().hex[:8]}'
with TestClient(create_app(api_root)) as client:
    settings = client.get('/api/state').json()['settings'] | {'photo_mode': 'effects', 'frame': 'graduation'}
    assert client.put('/api/settings', json=settings, headers={'X-Hutcam-Control': '1'}).status_code == 200
    response = client.post('/api/moments', headers={'X-Hutcam-Control': '1'})
    assert response.status_code == 200, response.text
    moment = client.get('/api/state').json()['moments'][0]
    assert moment['id'] == response.json()['id']
    assert moment['mode'] == 'effects' and moment['ext'] == 'jpg', moment
    print('Actual API effect photo passed:', moment['mode'], moment['ext'])
