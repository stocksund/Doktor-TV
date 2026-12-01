import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from hutcam.blink import BlinkBridge
from hutcam.transport import BufferedBlinkStream, StreamPacketError


def make_stream():
    stream = BufferedBlinkStream(SimpleNamespace(), {
        'command_id': 1, 'polling_interval': 1,
        'server': 'immis://example.test:443/session?client_id=1',
    })
    stream.target_reader = asyncio.StreamReader()
    stream.target_writer = Mock()
    return stream


def packet(payload, kind=0):
    return bytes([kind]) + (1).to_bytes(4, 'big') + len(payload).to_bytes(4, 'big') + payload


def test_video_packet_survives_fragmented_header_and_payload():
    async def run():
        stream = make_stream()
        writer = Mock()
        writer.is_closing.return_value = False
        writer.drain = AsyncMock()
        stream.clients = [writer]
        payload = b'\x47' + b'video' * 1024
        data = packet(b'control', kind=0x12) + packet(payload) + packet(payload)
        receiving = asyncio.create_task(stream.recv())
        # TCP/TLS reads can split a protocol header or payload at any byte.
        for offset in range(0, len(data), 7):
            stream.target_reader.feed_data(data[offset:offset + 7])
            await asyncio.sleep(0)
        stream.target_reader.feed_eof()
        await receiving
        assert writer.write.call_count == 2
        writer.write.assert_called_with(payload)
        stream.target_writer.close.assert_called_once()
    asyncio.run(run())


@pytest.mark.parametrize('data', [
    b'\x00\x00',
    packet(b'\x47video')[:-1],
    b'\x00' + (1).to_bytes(4, 'big') + (10_000_001).to_bytes(4, 'big'),
])
def test_invalid_or_truncated_packet_fails_without_hanging(data):
    async def run():
        stream = make_stream()
        stream.target_reader.feed_data(data)
        stream.target_reader.feed_eof()
        with pytest.raises(StreamPacketError):
            await stream.recv()
        stream.target_writer.close.assert_called_once()
    asyncio.run(run())


def test_command_end_stops_pending_transport_tasks():
    async def run():
        stream = make_stream()
        cancelled = []
        async def pending():
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.append(True)
        stream.auth = AsyncMock()
        stream.recv = pending
        stream.send = pending
        stream.poll = AsyncMock()
        stream.stop = Mock()
        await asyncio.wait_for(stream.feed(), 1)
        assert len(cancelled) == 2
        stream.stop.assert_called_once()
    asyncio.run(run())


def test_closed_audio_listener_does_not_interrupt_video():
    async def run():
        stream = make_stream()
        audio, video = Mock(), Mock()
        for writer in (audio, video):
            writer.is_closing.return_value = False
            writer.drain = AsyncMock()
        audio.drain.side_effect = ConnectionResetError()
        stream.clients = [audio, video]
        payload = b'\x47' + b'transport' * 20
        stream.target_reader.feed_data(packet(payload))
        stream.target_reader.feed_eof()
        await stream.recv()
        video.write.assert_called_once_with(payload)
        audio.close.assert_called_once()
    asyncio.run(run())


def test_short_live_sessions_report_disconnect_instead_of_no_video(monkeypatch):
    async def run():
        bridge = BlinkBridge(lambda: None)
        async def short_session():
            bridge.frame_version += 1
        bridge._session = short_session
        # No real cooldown needed, but the sessions themselves remain short.
        ticks = iter([100, 100, 100, 101, 200, 200, 200, 201, 300, 300, 300, 301])
        monkeypatch.setattr('hutcam.blink.time.monotonic', lambda: next(ticks, 400))
        await bridge._run()
        assert bridge.status == 'error'
        assert 'bricht wiederholt ab' in bridge.message
        assert 'Keine Videodaten' not in bridge.message
    asyncio.run(run())


def test_upstream_secrets_are_not_exposed_in_stream_errors(monkeypatch):
    async def run():
        bridge = BlinkBridge(lambda: None)
        bridge._session = AsyncMock(side_effect=RuntimeError('immis://private-token@example.test'))
        ticks = iter(range(100, 20000, 100))
        monkeypatch.setattr('hutcam.blink.time.monotonic', lambda: next(ticks))
        await bridge._run()
        assert 'private-token' not in str(bridge.public())
        assert bridge.last_error == 'Die Videoverbindung zu Blink wurde unterbrochen.'
    asyncio.run(run())
