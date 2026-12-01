"""Render the real React scene with local assets, without a network or Blink connection."""
import asyncio
import contextlib
import json
import mimetypes
import os
import shutil
from pathlib import Path
from urllib.parse import unquote, urlparse


class PhotoRenderError(Exception):
    pass


def browser_executable():
    configured = os.getenv('HUTCAM_BROWSER')
    if configured:
        return configured
    candidates = [
        Path(os.getenv('PROGRAMFILES', 'C:/Program Files')) / 'Google/Chrome/Application/chrome.exe',
        Path(os.getenv('PROGRAMFILES(X86)', 'C:/Program Files (x86)')) / 'Microsoft/Edge/Application/msedge.exe',
        Path(os.getenv('LOCALAPPDATA', 'C:/Users/Default/AppData/Local')) / 'Google/Chrome/Application/chrome.exe',
        Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    for executable in ('chromium', 'chromium-browser', 'google-chrome', 'microsoft-edge'):
        if found := shutil.which(executable):
            return found
    return None  # Use Playwright's installed Chromium, if present.


class PhotoRenderer:
    def __init__(self, static_root):
        self.static_root = Path(static_root).resolve()
        self.lock = asyncio.Lock()

    async def render(self, state, image=None):
        # A burst of requests must never launch an unbounded number of browsers.
        async with self.lock:
            task = asyncio.create_task(asyncio.to_thread(self._render, state, image))
            try:
                return await asyncio.shield(task)
            except asyncio.CancelledError:
                # Let the worker close its browser before server shutdown completes.
                with contextlib.suppress(Exception):
                    await task
                raise

    def _render(self, state, image):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise PhotoRenderError('Effektfotos benötigen die Pakete aus requirements.txt. Alternativ „Originalfoto“ wählen.') from None

        def local_asset(route):
            url = urlparse(route.request.url)
            if url.hostname != 'snapshot.invalid':
                route.abort()
                return
            if url.path == '/snapshot.json':
                route.fulfill(content_type='application/json', body=json.dumps(state))
                return
            if url.path == '/snapshot-frame.jpg' and image:
                route.fulfill(content_type='image/jpeg', body=image)
                return
            path = (self.static_root / unquote(url.path).lstrip('/')).resolve()
            if url.path == '/':
                path = self.static_root / 'index.html'
            if not path.is_relative_to(self.static_root) or not path.is_file():
                route.fulfill(status=404, body='Not found')
                return
            route.fulfill(content_type=mimetypes.guess_type(path.name)[0] or 'application/octet-stream',
                          body=path.read_bytes())

        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=browser_executable(), headless=True,
                                                      timeout=15000)
                try:
                    context = browser.new_context(viewport={'width': 1280, 'height': 720}, device_scale_factor=1,
                                                  locale='de-DE', timezone_id='Europe/Berlin',
                                                  service_workers='block', reduced_motion='no-preference')
                    context.route('**/*', local_asset)
                    page = context.new_page()
                    page.goto('http://snapshot.invalid/?photo=1', wait_until='domcontentloaded', timeout=15000)
                    page.wait_for_function('() => window.__photoReady === true', timeout=15000)
                    return page.locator('#stage').screenshot(type='jpeg', quality=92, animations='allow', timeout=10000)
                finally:
                    browser.close()
        except Exception:
            # Browser exceptions can contain user text or private process paths.
            raise PhotoRenderError('Effektfoto konnte nicht erstellt werden. Chrome/Edge bzw. Chromium prüfen oder „Originalfoto“ wählen.') from None
