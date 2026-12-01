"""One server-side photo timer, independent of open browser windows."""
import asyncio
import contextlib
import time


SECONDS_PER_MINUTE = 60
RETRY_SECONDS = 2


class AutoPhoto:
    def __init__(self, capture, unavailable, notify):
        self.capture = capture
        self.unavailable = unavailable
        self.notify = notify
        self.task = None
        self.config = (False, 5)
        self.next_at = None
        self.last_at = None
        self.message = None
        self.lock = asyncio.Lock()

    def public(self):
        return {'next_at': self.next_at, 'last_at': self.last_at, 'message': self.message}

    async def configure(self, enabled, minutes):
        async with self.lock:
            if self.config == (enabled, minutes):
                return
            await self._close()
            self.config = (enabled, minutes)
            self.message = None
            if enabled:
                self._schedule()
                self.task = asyncio.create_task(self._run())

    def _schedule(self):
        seconds = self.config[1] * SECONDS_PER_MINUTE
        self.next_at = time.time() + seconds
        self._deadline = asyncio.get_running_loop().time() + seconds

    def _message(self, value):
        if self.message != value:
            self.message = value
            self.notify()

    async def _run(self):
        while True:
            await asyncio.sleep(max(0, self._deadline - asyncio.get_running_loop().time()))
            problem = self.unavailable()
            while problem:
                self._message(problem)
                await asyncio.sleep(RETRY_SECONDS)
                problem = self.unavailable()
            try:
                await self.capture()
                self.last_at = time.time()
                self.message = None
            except Exception:
                self.message = 'Automatisches Foto fehlgeschlagen. Neuer Versuch nach dem eingestellten Intervall.'
            self._schedule()
            self.notify()

    async def close(self):
        async with self.lock:
            await self._close()
            self.config = (False, self.config[1])

    async def _close(self):
        if self.task:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.task
            self.task = None
        self.next_at = None
