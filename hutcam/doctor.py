"""Local face detection and a deliberately fixed party label, never identity recognition."""
import hashlib
import importlib.util
from pathlib import Path
import threading


MODEL_SHA256 = '8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4'
MODEL = Path(__file__).resolve().parents[1] / 'models' / 'face_detection_yunet_2023mar.onnx'


class DetectionError(Exception):
    pass


class DoctorOverlay:
    def __init__(self, model_path=MODEL):
        self.model_path = Path(model_path)
        self.enabled = False
        self.revision = 0
        self.error = None
        self._detector = None
        self._lock = threading.RLock()
        self._cv = self._np = None

    def public(self):
        available = self.model_path.is_file() and importlib.util.find_spec('cv2') is not None
        return {'available': available, 'enabled': self.enabled, 'error': self.error,
                'model': 'YuNet', 'label': 'Doktor'}

    def _prepare(self):
        if self._detector is not None:
            return
        try:
            import cv2
            import numpy
        except ImportError:
            raise DetectionError('Gesichtserkennung fehlt. Python-Pakete aus requirements.txt installieren.') from None
        if not self.model_path.is_file():
            raise DetectionError('Gesichtsmodell fehlt. scripts/fetch-face-model.py ausführen.')
        if hashlib.sha256(self.model_path.read_bytes()).hexdigest() != MODEL_SHA256:
            raise DetectionError('Das Gesichtsmodell ist beschädigt. Erneut herunterladen.')
        try:
            self._detector = cv2.FaceDetectorYN.create(str(self.model_path), '', (640, 640), 0.75, 0.3, 5000)
        except Exception:
            raise DetectionError('Das Gesichtsmodell konnte nicht geladen werden.') from None
        self._cv, self._np = cv2, numpy

    def configure(self, enabled):
        with self._lock:
            if enabled:
                self._prepare()
            self.enabled = enabled
            self.revision += 1
            self.error = None

    def _analyze(self, data):
        self._prepare()
        cv, np = self._cv, self._np
        image = cv.imdecode(np.frombuffer(data, dtype=np.uint8), cv.IMREAD_COLOR)
        if image is None:
            raise DetectionError('Das Bild konnte nicht gelesen werden. Bitte JPEG oder PNG verwenden.')
        height, width = image.shape[:2]
        if width * height > 24_000_000:
            raise DetectionError('Das Bild ist zu groß. Bitte auf maximal 24 Megapixel verkleinern.')
        # Detect at bounded size, then draw at original resolution. This keeps
        # face coordinates aligned through letterboxing in every browser window.
        scale = min(1.0, 640 / max(width, height))
        small = cv.resize(image, (max(1, round(width * scale)), max(1, round(height * scale)))) if scale < 1 else image
        self._detector.setInputSize((small.shape[1], small.shape[0]))
        _, faces = self._detector.detect(small)
        boxes = []
        if faces is not None:
            sx, sy = width / small.shape[1], height / small.shape[0]
            for face in faces:
                x, y, w, h = face[:4]
                x1, y1 = max(0, round(float(x) * sx)), max(0, round(float(y) * sy))
                x2, y2 = min(width - 1, round(float(x + w) * sx)), min(height - 1, round(float(y + h) * sy))
                if x2 <= x1 or y2 <= y1:
                    continue
                boxes.append((x1, y1, x2, y2))
                color = (150, 235, 175)  # BGR, soft green.
                thickness = max(2, round(width / 500))
                cv.rectangle(image, (x1, y1), (x2, y2), color, thickness, cv.LINE_AA)
                font_scale = max(0.5, min(1.1, width / 1350))
                (text_w, text_h), baseline = cv.getTextSize('Doktor', cv.FONT_HERSHEY_SIMPLEX, font_scale, thickness)
                label_w = min(width, text_w + 16)
                label_h = text_h + baseline + 12
                label_x = min(x1, max(0, width - label_w))
                label_y = y1 - label_h if y1 >= label_h else y1
                cv.rectangle(image, (label_x, label_y), (label_x + label_w, label_y + label_h), color, -1)
                cv.putText(image, 'Doktor', (label_x + 8, label_y + text_h + 5), cv.FONT_HERSHEY_SIMPLEX,
                           font_scale, (24, 35, 25), thickness, cv.LINE_AA)
        ok, jpeg = cv.imencode('.jpg', image, [cv.IMWRITE_JPEG_QUALITY, 86])
        if not ok:
            raise DetectionError('Das Vorschaubild konnte nicht erzeugt werden.')
        return jpeg.tobytes(), boxes

    def preview(self, data):
        with self._lock:
            try:
                return self._analyze(data)
            except DetectionError:
                raise
            except Exception:
                raise DetectionError('Das Foto konnte nicht verarbeitet werden. Bitte ein anderes JPEG oder PNG auswählen.') from None

    def annotate(self, data):
        with self._lock:
            if not self.enabled or self.error:
                return data
            try:
                result, _ = self._analyze(data)
                return result
            except Exception:
                # A broken detector must not interrupt the camera connection.
                self.error = 'Gesichtserkennung unterbrochen. Doktor-Modus aus- und wieder einschalten.'
                return data
