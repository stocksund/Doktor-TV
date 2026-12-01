"""Optional shared MP3 decoder attached to the existing local Blink transport."""
import asyncio
import contextlib
import os
import subprocess

import imageio_ffmpeg


class AudioRelay:
    def __init__(self, notify):
        self.notify = notify
        self.source = None
        self.generation = 0
        self.status = 'idle'
        self.message = None
        self.clients = set()
        self.task = None
        self.lock = asyncio.Lock()

    def public(self):
        return {'status': self.status, 'message': self.message, 'generation': self.generation,
                'listeners': len(self.clients)}

    def _state(self, status, message=None):
        if (status, message) != (self.status, self.message):
            self.status, self.message = status, message
            self.notify()

    def _finish(self, discard=False):
        for queue in tuple(self.clients):
            if discard or queue.full():
                while not queue.empty():
                    queue.get_nowait()
            queue.put_nowait(None)

    async def _stop(self):
        if self.task:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.task
            self.task = None
        self._finish(discard=True)

    async def attach(self, source):
        async with self.lock:
            if self.source == source:
                return
            await self._stop()
            self.source = source
            self.generation += 1
            self._state('idle')

    async def stream(self):
        queue = asyncio.Queue(maxsize=24)
        async with self.lock:
            if not self.source:
                return
            self.clients.add(queue)
            if not self.task or self.task.done():
                self.task = asyncio.create_task(self._run(self.source))
        try:
            while True:
                chunk = await queue.get()
                if chunk is None:
                    break
                yield chunk
        finally:
            async with self.lock:
                self.clients.discard(queue)
                if not self.clients:
                    await self._stop()
                    if self.status not in {'unavailable', 'error'}:
                        self._state('idle')

    async def _run(self, source):
        process = None
        received = False
        ended_clients = set()
        self._state('connecting')
        try:
            executable = os.getenv('HUTCAM_FFMPEG') or imageio_ffmpeg.get_ffmpeg_exe()
            process = subprocess.Popen([
                executable, '-hide_banner', '-loglevel', 'quiet', '-nostdin',
                '-probesize', '262144', '-analyzeduration', '1000000',
                '-rw_timeout', '15000000', '-i', source,
                '-map', '0:a:0', '-vn', '-c:a', 'libmp3lame', '-b:a', '64k',
                '-ac', '1', '-ar', '24000', '-write_xing', '0', '-id3v2_version', '0',
                '-flush_packets', '1', '-f', 'mp3', 'pipe:1',
            ], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            while True:
                async with asyncio.timeout(18):
                    chunk = await asyncio.to_thread(process.stdout.read1, 2048)
                if not chunk:
                    break
                received = True
                self._state('playing')
                for queue in tuple(self.clients):
                    if queue in ended_clients:
                        continue
                    if queue.full():
                        # End slow listeners instead of accumulating delayed audio.
                        while not queue.empty():
                            queue.get_nowait()
                        queue.put_nowait(None)
                        ended_clients.add(queue)
                    else:
                        queue.put_nowait(chunk)
            self._state('ended' if received else 'unavailable',
                        'Tonübertragung beendet.' if received else 'Kein unterstützter Kameraton empfangen.')
        except asyncio.CancelledError:
            raise
        except TimeoutError:
            self._state('unavailable', 'Kein Kameraton empfangen. Du kannst den Ton erneut starten.')
        except Exception:
            self._state('error', 'Die Audioverbindung konnte nicht aufgebaut werden.')
        finally:
            if process:
                if process.poll() is None:
                    process.kill()
                await asyncio.to_thread(process.wait)
                process.stdout.close()
            self._finish()
