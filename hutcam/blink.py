"""blinkpy adapter and a single camera-to-browser MJPEG bridge.

One upstream session feeds all local viewers. Reconnects are bounded and paced;
the camera's own Live View limits still apply. Optional audio shares this session.
"""
import asyncio
import contextlib
import logging
import os
import subprocess
import time

import aiohttp
import imageio_ffmpeg
from blinkpy.auth import BlinkTwoFARequiredError
from blinkpy.blinkpy import Blink
from blinkpy.livestream import BlinkLiveStream

from .transport import BufferedBlinkStream, StreamPacketError
from .auth import DeviceAuth
from .session import SessionCacheError
from .audio import AudioRelay

# Upstream debug/error messages can contain account data or signed stream URLs.
logging.getLogger("blinkpy").setLevel(logging.CRITICAL)


class CameraError(Exception):
    pass


class BlinkBridge:
    def __init__(self, notify, doctor=None, video_style=None, session_cache=None):
        self.notify = notify
        self.doctor = doctor
        self.video_style = video_style
        self.session_cache = session_cache
        self.remember_error = None
        self.raw_frame = None
        self.session = None
        self.blink = None
        self.auth_state = "disconnected"
        self.status = "stopped"
        self.message = "Noch keine Kamera verbunden."
        self.selected = None
        self.task = None
        self.lock = asyncio.Lock()
        self.frame = None
        self.frame_at = 0.0
        self.frame_version = 0
        self.frame_ready = asyncio.Condition()
        self.last_command = 0.0
        self.retry_at = None
        self.last_error = None
        self.audio = AudioRelay(self.notify)

    def public(self):
        cameras = []
        if self.auth_state == "connected" and self.blink:
            for name, cam in self.blink.cameras.items():
                cameras.append({"name": name, "type": cam.camera_type, "battery": cam.battery, "online": cam.online})
        return {"auth": self.auth_state, "status": self.status, "message": self.message,
                "selected": self.selected, "cameras": cameras, "has_frame": bool(self.frame),
                "frame_age": round(time.monotonic() - self.frame_at, 1) if self.frame else None,
                "retry_at": self.retry_at, "last_error": self.last_error,
                "remembered": bool(self.session_cache and self.session_cache.exists()),
                "remember_error": self.remember_error, "audio": self.audio.public()}

    async def connect(self, username=None, password=None):
        async with self.lock:
            if self.auth_state == "connecting":
                raise CameraError("Die Anmeldung läuft bereits.")
            await self.disconnect()
            saved = None
            self.remember_error = None
            if self.session_cache:
                try:
                    saved = self.session_cache.load(username)
                except SessionCacheError as error:
                    self.remember_error = str(error)
            if not username and not saved:
                raise CameraError(self.remember_error or 'Bitte zuerst bei Blink anmelden.')
            login_data = saved or {'username': username.strip()}
            if password is not None:
                login_data['password'] = password
            self.auth_state = "connecting"
            self.notify()
            self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=40))
            self.blink = Blink(session=self.session, refresh_rate=60)
            self.blink.auth = DeviceAuth(login_data, no_prompt=True, session=self.session, callback=self._save_session)
            try:
                async with asyncio.timeout(50):
                    success = await self.blink.start()
                if not success:
                    raise CameraError("Gespeicherte Blink-Anmeldung konnte nicht erneuert werden. Bitte erneut anmelden."
                                      if saved and not password else "Blink-Anmeldung fehlgeschlagen. Zugangsdaten und Kontostatus prüfen.")
                self._connected()
            except BlinkTwoFARequiredError:
                self.auth_state = "two_factor"
                self.message = "Bitte den von Blink gesendeten Bestätigungscode eingeben."
            except Exception as error:
                await self.disconnect()
                if isinstance(error, CameraError):
                    raise
                raise CameraError("Blink ist nicht erreichbar oder hat die Anmeldung abgelehnt.") from None
            finally:
                self.notify()

    def _connected(self):
        self.auth_state = "connected"
        self.selected = next(iter(self.blink.cameras), None)
        self.message = "Kamera auswählen und Live-Ansicht starten." if self.selected else "Keine Kameras in diesem Konto gefunden."
        self._save_session()

    def _save_session(self):
        if not self.session_cache or not self.blink:
            return
        previous = self.remember_error
        try:
            if self.session_cache.save(self.blink.auth.login_attributes):
                self.remember_error = None
        except SessionCacheError as error:
            self.remember_error = str(error)
        if previous != self.remember_error:
            self.notify()

    async def forget(self):
        await self.disconnect()
        if self.session_cache:
            try:
                self.session_cache.forget()
            except SessionCacheError as error:
                raise CameraError(str(error)) from None
        self.remember_error = None
        self.notify()

    async def verify(self, code):
        async with self.lock:
            if self.auth_state != "two_factor":
                raise CameraError("Bitte zuerst bei Blink anmelden.")
            try:
                async with asyncio.timeout(50):
                    # blinkpy 0.25.9 uses the OAuth verification flow.
                    success = await self.blink.send_2fa_code(code)
                if not success:
                    raise CameraError("Der Bestätigungscode wurde nicht akzeptiert.")
                self._connected()
            except CameraError:
                raise
            except Exception:
                raise CameraError("Bestätigung fehlgeschlagen. Code prüfen oder erneut anmelden.") from None
            finally:
                self.notify()

    async def select(self, name):
        async with self.lock:
            if self.auth_state != "connected" or name not in self.blink.cameras:
                raise CameraError("Diese Kamera ist nicht verbunden.")
            await self.stop()
            self.selected = name
            self.frame = None
            self.notify()

    async def start(self):
        async with self.lock:
            if self.auth_state != "connected" or not self.selected:
                raise CameraError("Bitte zuerst eine Blink-Kamera verbinden.")
            if self.task and not self.task.done():
                return
            self.status = "connecting"
            self.last_error = None
            self.message = "Live-Ansicht wird aufgebaut …"
            self.task = asyncio.create_task(self._run())
            self.notify()

    async def stop(self):
        if self.task:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self.task
            self.task = None
        await self.audio.attach(None)
        self.status = "stopped"
        self.retry_at = None
        self.message = "Live-Ansicht ist gestoppt."
        self.frame = None
        self.raw_frame = None
        self.notify()

    async def disconnect(self):
        await self.stop()
        self._save_session()
        if self.session:
            await self.session.close()
        self.session = self.blink = None
        self.auth_state = "disconnected"
        self.selected = None
        self.message = "Noch keine Kamera verbunden."
        self.notify()

    async def _run(self):
        failures = 0
        received_video = False
        while failures < 3:
            # Never hammer the cloud with repeated Live View commands.
            wait = max(0, 60 - (time.monotonic() - self.last_command))
            if wait:
                self.status = "reconnecting"
                self.retry_at = time.time() + wait
                self.message = "Blink-Sitzung beendet. Nächste Verbindung nach der Wartezeit."
                self.notify()
                await asyncio.sleep(wait)
            self.retry_at = None
            self.last_command = time.monotonic()
            self.status = "connecting"
            self.message = "Verbindung zur Hut-Kamera …"
            self.notify()
            started = time.monotonic()
            version = self.frame_version
            try:
                await self._session()
                self.last_error = None
            except asyncio.CancelledError:
                raise
            except NotImplementedError:
                self.last_error = "Blink liefert ein nicht unterstütztes Videoprotokoll."
            except StreamPacketError:
                self.last_error = "Blink hat unvollständige oder ungültige Videodaten gesendet."
            except TimeoutError:
                self.last_error = "Zeitüberschreitung beim Aufbau oder Empfang des Videobilds."
            except CameraError as error:
                self.last_error = str(error)
            except Exception:
                # Never expose upstream exceptions containing signed URLs or credentials.
                self.last_error = "Die Videoverbindung zu Blink wurde unterbrochen."
            got_frames = self.frame_version > version
            received_video = received_video or got_frames
            failures = 0 if time.monotonic() - started > 20 and got_frames else failures + 1
            self.frame = None
            self.status = "reconnecting"
            self.message = f"Blink-Sitzung beendet. Wiederverbindung ({failures or 1}/3)."
            self.notify()
        self.status = "error"
        self.message = ("Die Videoverbindung bricht wiederholt ab. Live-Ansicht erneut starten."
                        if received_video else "Keine Videodaten nach drei Versuchen. Kamera, WLAN und Blink-Konto prüfen.")
        self.notify()

    async def _session(self):
        stream = None
        process = None
        feed = None
        try:
            self.message = "Blink-Kamera wird aufgeweckt …"
            self.notify()
            async with asyncio.timeout(40):
                stream = await self.blink.cameras[self.selected].init_livestream()
                if isinstance(stream, BlinkLiveStream):
                    stream = BufferedBlinkStream.from_stream(stream)
                await stream.start(host="127.0.0.1")
            await self.audio.attach(stream.url)
            self.message = "Videoverbindung wird geöffnet …"
            self.notify()
            executable = os.getenv("HUTCAM_FFMPEG") or imageio_ffmpeg.get_ffmpeg_exe()
            # Arguments are passed as an array; the private TCP URL never enters a shell.
            process = subprocess.Popen([
                executable, "-hide_banner", "-loglevel", "error", "-nostdin",
                "-probesize", "32768", "-analyzeduration", "500000",
                "-rw_timeout", "15000000", "-i", stream.url, "-an",
                "-vf", "fps=12,scale=1280:-2", "-q:v", "5", "-f", "image2pipe", "-vcodec", "mjpeg", "pipe:1"
            ], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            async with asyncio.timeout(15):
                while not stream.clients:
                    if process.poll() is not None:
                        raise CameraError("Video-Brücke konnte nicht starten.")
                    await asyncio.sleep(0.05)
            feed = asyncio.create_task(stream.feed())
            self.message = "Warte auf das erste Kamerabild …"
            self.notify()
            buffer = bytearray()
            while True:
                async with asyncio.timeout(20):
                    chunk = await asyncio.to_thread(process.stdout.read1, 65536)
                if not chunk:
                    if feed.done():
                        feed.result()
                    break
                buffer.extend(chunk)
                if len(buffer) > 10_000_000:
                    raise CameraError("Ungültige Videodaten.")
                while True:
                    start = buffer.find(b"\xff\xd8")
                    end = buffer.find(b"\xff\xd9", max(0, start))
                    if start < 0 or end < 0:
                        break
                    raw = bytes(buffer[start:end + 2])
                    del buffer[:end + 2]
                    received_at = time.monotonic()
                    output = await asyncio.to_thread(self.video_style.clean, raw) if self.video_style else raw
                    if self.doctor and self.doctor.enabled:
                        revision = self.doctor.revision
                        previous_error = self.doctor.error
                        clean = output
                        output = await asyncio.to_thread(self.doctor.annotate, clean)
                        if self.doctor.revision != revision:
                            output = clean
                        if self.doctor.error != previous_error:
                            self.notify()
                    self.raw_frame = raw
                    self.frame = output
                    self.frame_at = received_at
                    self.frame_version += 1
                    async with self.frame_ready:
                        self.frame_ready.notify_all()
                    if self.status != "live":
                        self.status = "live"
                        self.message = "Blink Live-Ansicht · Ton bei Bedarf einschalten"
                        self.notify()
        finally:
            await self.audio.attach(None)
            if process:
                if process.poll() is None:
                    process.kill()
                await asyncio.to_thread(process.wait)
                process.stdout.close()
            if stream:
                stream.stop()
                if stream.server:
                    await stream.server.wait_closed()
            if feed:
                feed.cancel()
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await feed

    async def mjpeg(self):
        last = -1
        while True:
            async with self.frame_ready:
                try:
                    await asyncio.wait_for(self.frame_ready.wait_for(lambda: self.frame_version != last and self.frame is not None), 15)
                except TimeoutError:
                    continue
                last = self.frame_version
                frame = self.frame
            if frame:
                yield b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(frame)).encode() + b"\r\n\r\n" + frame + b"\r\n"
