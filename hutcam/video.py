"""Local camera presentation, shared by MJPEG and newly captured photos."""
import cv2
import numpy as np


class VideoStyle:
    def __init__(self, settings):
        self.configure(settings)

    def configure(self, settings):
        self.logo = (settings['hide_blink_logo'], settings['logo_width'], settings['logo_height'])

    def clean(self, data):
        hidden, width_percent, height_percent = self.logo
        if not hidden:
            return data
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError('Das Kamerabild konnte nicht verarbeitet werden.')
        height, width = image.shape[:2]
        right = min(width, max(1, round(width * width_percent / 100)))
        bottom = min(height, max(1, round(height * height_percent / 100)))
        image[:bottom, :right] = (25, 27, 29)
        # An opaque patch actually replaces the watermark pixels, including in downloads.
        scale = min(right / 145, bottom / 58)
        if scale >= 0.2:
            thickness = max(1, round(scale * 2))
            (text_width, text_height), _ = cv2.getTextSize('DOKTOR TV', cv2.FONT_HERSHEY_SIMPLEX, scale * 0.65, thickness)
            cv2.putText(image, 'DOKTOR TV', (max(1, (right - text_width) // 2),
                        max(text_height, (bottom + text_height) // 2)), cv2.FONT_HERSHEY_SIMPLEX,
                        scale * 0.65, (180, 225, 244), thickness, cv2.LINE_AA)
        ok, jpeg = cv2.imencode('.jpg', image, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if not ok:
            raise ValueError('Die Logo-Blende konnte nicht erzeugt werden.')
        return jpeg.tobytes()
