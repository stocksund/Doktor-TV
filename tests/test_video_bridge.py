"""Exercise actual FFmpeg decoding over TCP, without a Blink account."""
import asyncio
import subprocess
from types import SimpleNamespace

import imageio_ffmpeg
import pytest
import cv2
import numpy as np
from pathlib import Path

from hutcam.blink import BlinkBridge
from hutcam.doctor import DoctorOverlay
from hutcam.video import VideoStyle
from hutcam.storage import DEFAULTS


@pytest.mark.parametrize('doctor_enabled', [False, True])
def test_tcp_transport_stream_becomes_browser_jpeg(tmp_path, doctor_enabled):
    video = tmp_path / 'test.ts'
    executable = imageio_ffmpeg.get_ffmpeg_exe()
    source_args = ['-loop', '1', '-i', str(Path(__file__).parent / 'fixtures' / 'face.png'), '-r', '12'] if doctor_enabled else ['-f', 'lavfi', '-i', 'testsrc=size=320x240:rate=12']
    subprocess.run([executable, '-hide_banner', '-loglevel', 'error', *source_args, '-t', '3', '-c:v', 'mpeg2video',
                    '-f', 'mpegts', str(video)], check=True, timeout=20,
                   creationflags=subprocess.CREATE_NO_WINDOW)
    transport = video.read_bytes()

    class SyntheticStream:
        def __init__(self):
            self.clients = []
            self.server = None

        async def start(self, host):
            async def join(reader, writer):
                self.clients.append(writer)
                try:
                    await reader.read()
                finally:
                    writer.close()
            self.server = await asyncio.start_server(join, host, 0)
            port = self.server.sockets[0].getsockname()[1]
            self.url = f'tcp://127.0.0.1:{port}'

        async def feed(self):
            for offset in range(0, len(transport), 8192):
                for writer in self.clients:
                    writer.write(transport[offset:offset+8192])
                    await writer.drain()
                await asyncio.sleep(.005)
            for writer in self.clients:
                writer.close()

        def stop(self):
            self.server.close()
            for writer in self.clients:
                writer.close()

    async def run():
        stream = SyntheticStream()
        async def init():
            return stream
        detector = DoctorOverlay()
        detector.configure(doctor_enabled)
        bridge = BlinkBridge(lambda: None, detector, VideoStyle(DEFAULTS))
        bridge.selected = 'Synthetic hat'
        bridge.blink = SimpleNamespace(cameras={bridge.selected: SimpleNamespace(init_livestream=init)})
        await asyncio.wait_for(bridge._session(), 30)
        assert bridge.frame.startswith(b'\xff\xd8')
        assert bridge.frame.endswith(b'\xff\xd9')
        assert bridge.frame_version > 1
        assert bridge.raw_frame
        masked = cv2.imdecode(np.frombuffer(bridge.frame, np.uint8), cv2.IMREAD_COLOR)
        assert np.max(masked[3, 3]) < 40  # The opaque logo patch reaches the actual MJPEG frame.
        if doctor_enabled:
            assert bridge.frame != bridge.raw_frame
            image = cv2.imdecode(np.frombuffer(bridge.frame, np.uint8), cv2.IMREAD_COLOR)
            b, g, r = image[:, :, 0].astype(int), image[:, :, 1].astype(int), image[:, :, 2].astype(int)
            assert np.count_nonzero((g > r + 25) & (g > b + 40)) > 500
        browser = bridge.mjpeg()
        message = await anext(browser)
        assert message.startswith(b'--frame\r\nContent-Type: image/jpeg')
        assert bridge.frame in message
        await browser.aclose()
    asyncio.run(run())
