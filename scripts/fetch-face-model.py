"""Download the small YuNet model from OpenCV Zoo and verify its LFS digest."""
import hashlib
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'models' / 'face_detection_yunet_2023mar.onnx'
SHA256 = '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4'
URL = 'https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx'


def main():
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    if MODEL.exists() and hashlib.sha256(MODEL.read_bytes()).hexdigest() == SHA256:
        print('YuNet model already verified.')
        return
    with urlopen(URL, timeout=45) as response:
        data = response.read(1_000_000)
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise RuntimeError('YuNet download failed its SHA-256 check. Existing model was not changed.')
    MODEL.write_bytes(data)
    print(f'YuNet model verified: {len(data)} bytes.')


if __name__ == '__main__':
    main()
