"""Blink IMMI transport with complete packet reads and bounded task lifetime."""
import asyncio
import contextlib

from blinkpy.livestream import BlinkLiveStream


class StreamPacketError(Exception):
    pass


class BufferedBlinkStream(BlinkLiveStream):
    @classmethod
    def from_stream(cls, stream):
        # Keep blinkpy's authentication and command handling; replace its reader.
        return cls(stream.camera, {
            'command_id': stream.command_id,
            'polling_interval': stream.polling_interval,
            'server': stream.target.geturl(),
        })

    async def recv(self):
        try:
            while True:
                try:
                    header = await self.target_reader.readexactly(9)
                except asyncio.IncompleteReadError as error:
                    if error.partial:
                        raise StreamPacketError('Unvollständiger Blink-Paketkopf.') from None
                    return
                size = int.from_bytes(header[5:9], 'big')
                if size > 10_000_000:
                    raise StreamPacketError('Ungültige Blink-Paketgröße.')
                try:
                    payload = await self.target_reader.readexactly(size)
                except asyncio.IncompleteReadError:
                    raise StreamPacketError('Unvollständiges Blink-Videopaket.') from None
                if header[0] != 0 or not payload or payload[0] != 0x47:
                    continue
                for writer in tuple(self.clients):
                    if not writer.is_closing():
                        try:
                            writer.write(payload)
                            await writer.drain()
                        except (ConnectionError, OSError):
                            # Muting closes only the audio decoder, never the video upstream.
                            writer.close()
        finally:
            if self.target_writer:
                self.target_writer.close()

    async def feed(self):
        tasks = []
        try:
            await self.auth()
            tasks = [asyncio.create_task(operation()) for operation in (self.recv, self.send, self.poll)]
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        finally:
            self.stop()
            for task in tasks:
                task.cancel()
            if tasks:
                with contextlib.suppress(TimeoutError):
                    async with asyncio.timeout(5):
                        await asyncio.gather(*tasks, return_exceptions=True)
