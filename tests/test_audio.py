"""Real MPEG-TS -> MJPEG and MP3 decoders share one synthetic camera session."""
import asyncio
import contextlib
import os
import subprocess
from types import SimpleNamespace

import imageio_ffmpeg
import numpy as np
import pytest

from hutcam.blink import BlinkBridge


@pytest.mark.parametrize('has_audio', [True, False])
def test_optional_audio_keeps_video_running(tmp_path, has_audio):
    executable = imageio_ffmpeg.get_ffmpeg_exe()
    video = tmp_path / 'source.ts'
    flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    inputs = ['-f', 'lavfi', '-i', 'testsrc=size=320x240:rate=12']
    if has_audio:
        inputs += ['-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=24000']
    subprocess.run([executable, '-hide_banner', '-loglevel', 'error', *inputs,
                    '-t', '6', '-c:v', 'mpeg2video', '-g', '6', '-c:a', 'aac',
                    '-f', 'mpegts', str(video)], check=True, timeout=20, creationflags=flags)
    payload = video.read_bytes()

    class CameraStream:
        def __init__(self):
            self.clients = set()

        async def start(self, host):
            async def join(reader, writer):
                self.clients.add(writer)
                try:
                    await reader.read()
                finally:
                    self.clients.discard(writer)
                    writer.close()
            self.server = await asyncio.start_server(join, host, 0)
            self.url = f'tcp://127.0.0.1:{self.server.sockets[0].getsockname()[1]}'

        async def feed(self):
            while True:
                for offset in range(0, len(payload), 1316):
                    for writer in tuple(self.clients):
                        try:
                            writer.write(payload[offset:offset + 1316])
                            await writer.drain()
                        except (ConnectionError, OSError):
                            writer.close()
                    await asyncio.sleep(.01)

        def stop(self):
            self.server.close()
            for writer in tuple(self.clients):
                writer.close()

    async def until(predicate, seconds=15):
        async with asyncio.timeout(seconds):
            while not predicate():
                await asyncio.sleep(.02)

    async def run():
        bridge = BlinkBridge(lambda: None)
        stream = CameraStream()
        sessions = []
        async def init():
            sessions.append(True)
            return stream
        bridge.selected = 'Synthetic'
        bridge.blink = SimpleNamespace(cameras={'Synthetic': SimpleNamespace(init_livestream=init)})
        session = asyncio.create_task(bridge._session())
        first = second = None
        try:
            await until(lambda: bridge.frame_version > 2)
            assert bridge.audio.task is None  # Listening is opt-in.
            first = bridge.audio.stream()
            chunk = await asyncio.wait_for(anext(first, None), 20)
            if not has_audio:
                assert chunk is None
                assert bridge.audio.status == 'unavailable'
                version = bridge.frame_version
                await until(lambda: bridge.frame_version > version + 2)
                return
            assert chunk
            shared_decoder = bridge.audio.task
            second = bridge.audio.stream()
            other = await asyncio.wait_for(anext(second), 10)
            assert other and bridge.audio.task is shared_decoder
            assert len(bridge.audio.clients) == 2
            await second.aclose()
            assert bridge.audio.task is shared_decoder
            audio_data = bytearray(chunk)
            while len(audio_data) < 12000:
                audio_data.extend(await asyncio.wait_for(anext(first), 10))
            version = bridge.frame_version
            await first.aclose()
            assert bridge.audio.task is None
            await until(lambda: bridge.frame_version > version + 2)
            assert len(sessions) == 1
            # Validate audible PCM, not merely nonempty HTTP bytes.
            decoded = subprocess.run([executable, '-hide_banner', '-loglevel', 'error',
                                      '-f', 'mp3', '-i', 'pipe:0', '-f', 's16le', 'pipe:1'],
                                     input=bytes(audio_data), capture_output=True, timeout=10,
                                     creationflags=flags, check=True)
            pcm = np.frombuffer(decoded.stdout, dtype='<i2').astype(float)
            assert len(pcm) > 10000 and np.sqrt(np.mean(pcm ** 2)) > 100
        finally:
            for listener in (first, second):
                if listener:
                    await listener.aclose()
            session.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await session
            assert bridge.audio.task is None
            assert bridge.audio.source is None
    asyncio.run(run())
