import asyncio
import contextlib
import json
import os
import random
import sqlite3
import time
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, SecretStr, ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .blink import BlinkBridge, CameraError
from .config import CredentialConfigError, load_blink_credentials
from .storage import Store
from .doctor import DoctorOverlay, DetectionError
from .video import VideoStyle
from .autophoto import AutoPhoto
from .session import SessionCache
from .photos import PhotoRenderer, PhotoRenderError

ROOT = Path(__file__).resolve().parent.parent
CHALLENGES = [
    ("Die Ehrenrunde", "Dreh eine feierliche Runde. Winke dabei wie frisch zum König der Wissenschaft gekrönt.", "60 Sekunden"),
    ("Die Dankesrede", "Bedanke dich in drei Sätzen bei Kaffee, WLAN und deiner letzten funktionierenden Gehirnzelle.", "30 Sekunden"),
    ("Akademischer Luftgitarrist", "Spiele dein imaginäres Gitarrensolo. Der Hut übernimmt die Konzertübertragung.", "30 Sekunden"),
    ("Fachbegriff-Bingo", "Erkläre deinen Abschluss mit genau drei Fachbegriffen. Die Runde erfindet die Übersetzung.", "60 Sekunden"),
    ("Der Hut hat das Wort", "Gib deinem Hut eine Stimme. Was hat er während deiner Abschlussarbeit alles ertragen?", "45 Sekunden"),
    ("Ehrendoktor der Tanzfläche", "Erfinde einen Tanzschritt und benenne ihn nach deinem schwierigsten Prüfungsfach.", "45 Sekunden"),
    ("Wissenschaftlicher Toast", "Halte einen Toast, der die Wörter Hypothese, Konfetti und Feierabend enthält.", "30 Sekunden"),
    ("Peer Review", "Lass dir von zwei Gästen deine beste Tanzbewegung wissenschaftlich begutachten.", "45 Sekunden"),
    ("Die mündliche Prüfung", "Verteidige die These: Pommes sind ein vollwertiges Forschungsinstrument.", "30 Sekunden"),
    ("Datenerhebung", "Sammle drei möglichst feierliche High-Fives. Der Hut führt Protokoll.", "45 Sekunden"),
    ("Die Feldstudie", "Interviews mit zwei Gästen: Was wäre ihr völlig unnötiges Dissertationsthema?", "60 Sekunden"),
]
PARTY_LINES = [
    'Eilmeldung: Hut überqualifiziert.',
    'Peer-reviewed von der Tanzfläche.',
    'Korrelation zwischen Konfetti und guter Laune bestätigt.',
    'Doktor der angewandten Feierabendwissenschaften.',
    'Diese Tanzbewegung benötigt keine weitere Quellenangabe.',
    'Versuchsreihe erfolgreich. Bitte weiterfeiern.',
    'Statistisch signifikant gut drauf.',
    'Die nächste Runde ist noch nicht ausreichend erforscht.',
]


class Party:
    def __init__(self, root):
        self.store = Store(root)
        self.clients = set()
        self.doctor = DoctorOverlay()
        if self.store.settings().get('doctor_enabled'):
            try:
                self.doctor.configure(True)
            except DetectionError as error:
                self.doctor.error = str(error)
        self.video_style = VideoStyle(self.store.settings())
        self.bridge = BlinkBridge(self.notify, self.doctor, self.video_style,
                                  SessionCache(root / 'blink-session.dat'))
        self.source = "demo"
        self.demo_playing = True
        self.started = None
        self.challenge = None
        self.challenge_end = None
        self.party_effect = None
        self.photobooth = None
        self.photo_task = None
        self.auto_photo = None
        self.photo_renderer = PhotoRenderer(ROOT / 'static')
        self.confetti_at = None
        self.settings_lock = asyncio.Lock()

    def state(self):
        return {"settings": self.store.settings(), "source": self.source, "demo_playing": self.demo_playing,
                "started": self.started, "server_time": time.time(), "challenge": self.challenge,
                "challenge_end": self.challenge_end, "camera": self.bridge.public(), "moments": self.store.moments(),
                "doctor": self.doctor.public(), "party_effect": self.party_effect,
                "photobooth": self.photobooth, "confetti_at": self.confetti_at,
                "auto_photo": self.auto_photo.public() if self.auto_photo else None}

    def emit(self, event, data):
        if event == 'confetti':
            self.confetti_at = data['at']
        for queue in tuple(self.clients):
            if queue.full():
                queue.get_nowait()
            queue.put_nowait((event, data))

    def notify(self):
        self.emit("state", self.state())


class Login(BaseModel):
    username: str = Field(min_length=3, max_length=254)
    password: SecretStr = Field(min_length=1, max_length=512)


class Code(BaseModel):
    code: str = Field(pattern=r"^\d{6,8}$")


class Settings(BaseModel):
    graduate: str = Field(min_length=1, max_length=48)
    subtitle: str = Field(max_length=64)
    show_identity: bool = False
    caption: str = Field(max_length=100)
    effect: str = Field(pattern="^(original|disco|retro|mono|night|dream|comic)$")
    frame: str = Field(default="none", pattern="^(none|graduation|disco|lab)$")
    doctor_enabled: bool = False
    hide_blink_logo: bool = True
    logo_width: int = Field(default=11, ge=8, le=22)
    logo_height: int = Field(default=10, ge=6, le=18)
    auto_photo_enabled: bool = False
    auto_photo_minutes: int = Field(default=5, ge=1, le=60)
    photo_mode: str = Field(default='original', pattern='^(original|effects)$')


class Selection(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class Source(BaseModel):
    source: str = Field(pattern="^(demo|blink)$")


def create_app(data_dir=None):
    async def login_from_config(p, path):
        try:
            credentials = load_blink_credentials(path)
            if credentials:
                p.source = "blink"
                await p.bridge.connect(*credentials)
            elif p.bridge.session_cache.exists():
                p.source = 'blink'
                await p.bridge.connect()
        except (CredentialConfigError, CameraError) as error:
            p.source = "blink"
            p.bridge.message = str(error)
            p.notify()

    @asynccontextmanager
    async def lifespan(app):
        local_data = Path(data_dir or os.getenv("HUTCAM_DATA_DIR", ROOT / "data"))
        app.state.party = Party(local_data)
        p = app.state.party
        p.auto_photo = AutoPhoto(lambda: capture_moment(p), lambda: auto_photo_unavailable(p), p.notify)
        saved = p.store.settings()
        await p.auto_photo.configure(saved['auto_photo_enabled'], saved['auto_photo_minutes'])
        app.state.blink_login = asyncio.create_task(
            login_from_config(app.state.party, local_data / "blink.local.toml")
        )
        try:
            yield
        finally:
            await app.state.party.auto_photo.close()
            app.state.blink_login.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await app.state.blink_login
            if app.state.party.photo_task:
                app.state.party.photo_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await app.state.party.photo_task
            await app.state.party.bridge.disconnect()
            app.state.party.store.close()

    app = FastAPI(title="MartinSnap API", lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]", "testserver"])

    @app.middleware("http")
    async def local_security(request: Request, call_next):
        if request.method in {"POST", "PUT", "DELETE", "PATCH"}:
            origin = request.headers.get("origin")
            if request.headers.get("x-hutcam-control") != "1" or (origin and urlparse(origin).netloc != request.headers.get("host")):
                return JSONResponse({"detail": "Diese Aktion muss aus der lokalen Regie kommen."}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self'; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(CameraError)
    async def camera_error(request, error):
        return JSONResponse({"detail": str(error)}, status_code=409)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, error):
        # FastAPI's default validation response echoes submitted values, including
        # invalid credentials. Keep the response free of all submitted input.
        return JSONResponse({"detail": "Bitte die Eingaben überprüfen."}, status_code=422)

    @app.exception_handler(DetectionError)
    async def detection_error(request, error):
        return JSONResponse({"detail": str(error)}, status_code=409)

    @app.exception_handler(PhotoRenderError)
    async def photo_error(request, error):
        return JSONResponse({'detail': str(error)}, status_code=409)

    def party(request):
        return request.app.state.party

    @app.get("/api/state")
    async def state(request: Request):
        return party(request).state()

    @app.get("/api/events")
    async def events(request: Request):
        p = party(request)
        queue = asyncio.Queue(maxsize=32)
        p.clients.add(queue)
        async def generate():
            try:
                yield "event: state\ndata: " + json.dumps(p.state()) + "\n\n"
                while True:
                    try:
                        event, data = await asyncio.wait_for(queue.get(), 15)
                        yield f"event: {event}\ndata: {json.dumps(data)}\n\n"
                    except TimeoutError:
                        yield ": heartbeat\n\n"
            finally:
                p.clients.discard(queue)
        return StreamingResponse(generate(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})

    async def apply_settings(p, value):
        if value.doctor_enabled != p.doctor.enabled or p.doctor.error:
            await asyncio.to_thread(p.doctor.configure, value.doctor_enabled)
        p.store.save_settings(value.model_dump())
        p.video_style.configure(value.model_dump())
        await p.auto_photo.configure(value.auto_photo_enabled, value.auto_photo_minutes)
        p.notify()
        return p.state()

    @app.put("/api/settings")
    async def settings(value: Settings, request: Request):
        p = party(request)
        async with p.settings_lock:
            return await apply_settings(p, value)

    @app.patch('/api/settings')
    async def patch_settings(value: dict, request: Request):
        p = party(request)
        async with p.settings_lock:
            # Merge against the latest server state, so separate windows can
            # change different controls without overwriting each other.
            if value.keys() - Settings.model_fields.keys():
                raise HTTPException(422, 'Bitte die Eingaben überprüfen.')
            try:
                updated = Settings.model_validate(p.store.settings() | value)
            except ValidationError:
                raise HTTPException(422, 'Bitte die Eingaben überprüfen.') from None
            return await apply_settings(p, updated)

    @app.post('/api/doctor/preview')
    async def doctor_preview(request: Request):
        if request.headers.get('content-type', '').split(';')[0] not in {'image/jpeg', 'image/png'}:
            raise HTTPException(415, 'Bitte ein JPEG- oder PNG-Bild auswählen.')
        image = bytearray()
        async for chunk in request.stream():
            image.extend(chunk)
            if len(image) > 8_000_000:
                raise HTTPException(413, 'Das Bild darf höchstens 8 MB groß sein.')
        result, boxes = await asyncio.to_thread(party(request).doctor.preview, bytes(image))
        return Response(result, media_type='image/jpeg', headers={'X-Doctor-Faces': str(len(boxes))})

    @app.post("/api/blink/login")
    async def login(value: Login, request: Request):
        p = party(request)
        await p.bridge.connect(value.username.strip(), value.password.get_secret_value())
        return p.state()

    @app.post("/api/blink/verify")
    async def verify(value: Code, request: Request):
        p = party(request)
        await p.bridge.verify(value.code)
        return p.state()

    @app.post("/api/blink/disconnect")
    async def disconnect(request: Request):
        p = party(request)
        async with p.bridge.lock:
            await p.bridge.disconnect()
        p.notify()
        return p.state()

    @app.post("/api/blink/select")
    async def select(value: Selection, request: Request):
        p = party(request)
        await p.bridge.select(value.name)
        return p.state()

    @app.post('/api/blink/forget')
    async def forget(request: Request):
        p = party(request)
        async with p.bridge.lock:
            await p.bridge.forget()
        return p.state()

    @app.post("/api/source")
    async def source(value: Source, request: Request):
        p = party(request)
        async with p.bridge.lock:
            await p.bridge.stop()
            p.source = value.source
        p.notify()
        return p.state()

    @app.post("/api/stream/{action}")
    async def stream_action(action: str, request: Request):
        p = party(request)
        if action not in {"start", "stop"}:
            raise HTTPException(404, "Unbekannte Aktion.")
        if p.source == "demo":
            p.demo_playing = action == "start"
        elif action == "start":
            await p.bridge.start()
        else:
            async with p.bridge.lock:
                await p.bridge.stop()
        p.notify()
        return p.state()

    @app.get("/api/stream.mjpeg")
    async def video(request: Request):
        p = party(request)
        if p.source != "blink" or p.bridge.status not in {"live", "connecting", "reconnecting"}:
            raise HTTPException(409, "Es läuft keine Blink-Sitzung.")
        return StreamingResponse(p.bridge.mjpeg(), media_type="multipart/x-mixed-replace; boundary=frame")

    @app.get('/api/audio.mp3')
    async def audio(request: Request):
        p = party(request)
        if p.source != 'blink' or p.bridge.status != 'live' or not p.bridge.audio.source:
            raise HTTPException(409, 'Für den Kameraton zuerst die Live-Ansicht starten.')
        return StreamingResponse(p.bridge.audio.stream(), media_type='audio/mpeg',
                                 headers={'X-Accel-Buffering': 'no', 'Accept-Ranges': 'none'})

    @app.post("/api/party/{action}")
    async def party_action(action: str, request: Request):
        p = party(request)
        if action == "start":
            p.started = p.started or time.time()
        elif action == "confetti":
            p.emit("confetti", {"at": time.time()})
        elif action in {"applause", "stamp", "headline"}:
            at = time.time()
            p.party_effect = {"kind": action, "at": at, "ends_at": at + 6,
                              "text": random.choice(PARTY_LINES) if action == "headline" else "BESTANDEN!"}
        elif action == "effect-clear":
            p.party_effect = None
        elif action == "photobooth":
            if p.photo_task and not p.photo_task.done():
                raise HTTPException(409, "Der Foto-Countdown läuft bereits.")
            if p.source == "blink" and (p.bridge.status != "live" or p.bridge.frame is None):
                raise HTTPException(409, "Für die Fotobox zuerst die Live-Ansicht starten.")
            if p.store.moment_count() >= 100:
                raise HTTPException(409, "Die Galerie ist voll (100 Bilder). Erst Bilder herunterladen und löschen.")
            p.photobooth = {"ends_at": time.time() + 3, "error": None, "flash_at": None, "capturing": False}
            p.photo_task = asyncio.create_task(photobooth(p, p.source, p.bridge.selected))
        elif action == "challenge":
            available = [c for c in CHALLENGES if not p.challenge or c[0] != p.challenge["title"]]
            title, description, duration = random.choice(available)
            p.challenge = {"title": title, "description": description, "duration": duration}
            p.challenge_end = None
        elif action == "challenge-start":
            if not p.challenge:
                raise HTTPException(409, "Zuerst eine Aufgabe ziehen.")
            p.challenge_end = time.time() + int(p.challenge["duration"].split()[0])
        elif action == "challenge-clear":
            p.challenge = p.challenge_end = None
        else:
            raise HTTPException(404, "Unbekannte Aktion.")
        p.notify()
        return p.state()

    def auto_photo_unavailable(p):
        if p.store.moment_count() >= 100:
            return 'Galerie voll. Zum Fortsetzen Bilder herunterladen und löschen.'
        if p.photo_task and not p.photo_task.done():
            return 'Die Fotobox läuft. Automatisches Foto wartet.'
        if (p.source != 'blink' or p.bridge.status != 'live' or p.bridge.frame is None
                or time.monotonic() - p.bridge.frame_at > 5):
            return 'Wartet auf ein aktuelles Blink-Livebild.'
        return None

    async def capture_moment(p):
        if p.store.moment_count() >= 100:
            raise HTTPException(409, 'Die Galerie ist voll (100 Bilder). Erst Bilder herunterladen und löschen.')
        settings = p.store.settings()
        mode = settings['photo_mode']
        scene = p.state()
        captured_at = datetime.fromtimestamp(scene['server_time'], timezone.utc).isoformat()
        if p.source == "demo":
            image = (ROOT / "static" / "demo.svg").read_bytes()
            ext, source = "svg", "demo"
        else:
            if p.bridge.status != "live" or p.bridge.frame is None or time.monotonic() - p.bridge.frame_at > 5:
                raise HTTPException(409, "Noch kein aktuelles Live-Bild verfügbar.")
            image, ext, source = p.bridge.raw_frame or p.bridge.frame, "jpg", "blink"
            try:
                image = await asyncio.to_thread(VideoStyle(settings).clean, image)
            except ValueError:
                raise HTTPException(409, "Das Kamerabild konnte nicht verarbeitet werden.") from None
        if mode == 'effects':
            if source == 'blink' and settings['doctor_enabled'] and not scene['doctor']['error']:
                image, _ = await asyncio.to_thread(p.doctor.preview, image)
            image = await p.photo_renderer.render(scene, image if source == 'blink' else None)
            ext = 'jpg'
        try:
            ident = p.store.add_moment(image, ext, source, mode=mode, name=settings['graduate'], created=captured_at)
        except ValueError as error:
            raise HTTPException(409, str(error)) from None
        except (OSError, sqlite3.Error):
            raise HTTPException(409, 'Foto konnte nicht gespeichert werden. Speicherplatz und Schreibrechte im Datenordner prüfen.') from None
        return ident

    async def photobooth(p, expected_source, expected_camera):
        try:
            await asyncio.sleep(max(0, p.photobooth['ends_at'] - time.time()))
            if p.source != expected_source or (p.source == 'blink' and p.bridge.selected != expected_camera):
                raise HTTPException(409, 'Bildquelle geändert. Fotobox bitte erneut starten.')
            p.photobooth['capturing'] = True
            p.notify()
            await capture_moment(p)
            p.photobooth = {"ends_at": None, "error": None, "flash_at": time.time()}
            p.emit('confetti', {"at": time.time()})
        except (HTTPException, PhotoRenderError, DetectionError) as error:
            p.photobooth = {"ends_at": None, "error": error.detail if isinstance(error, HTTPException) else str(error), "flash_at": None}
        finally:
            p.notify()

    @app.post("/api/moments")
    async def capture(request: Request):
        p = party(request)
        ident = await capture_moment(p)
        p.notify()
        return {"id": ident}

    @app.get("/api/moments/{ident}")
    async def moment(ident: str, request: Request, download: bool = False):
        path = party(request).store.moment_path(ident)
        if path is None or not path.is_file():
            raise HTTPException(404, "Moment nicht gefunden.")
        return FileResponse(path, filename=f"martinsnap-{ident[:8]}{path.suffix}" if download else None,
                            media_type="image/svg+xml" if path.suffix == ".svg" else "image/jpeg")

    @app.delete("/api/moments/{ident}")
    async def delete(ident: str, request: Request):
        p = party(request)
        if not p.store.delete_moment(ident):
            raise HTTPException(404, "Moment nicht gefunden.")
        p.notify()
        return {"deleted": ident}

    app.mount("/", StaticFiles(directory=ROOT / "static", html=True), name="frontend")
    return app


app = create_app()
