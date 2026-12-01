"""Check the built React UI against an isolated local FastAPI server."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import imageio_ffmpeg
import cv2
import numpy as np
import urllib.request
from uuid import uuid4
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / 'test-results'
OUTPUT.mkdir(exist_ok=True)
env = os.environ.copy()
env['HUTCAM_DATA_DIR'] = str(OUTPUT / f'ui-party-{uuid4().hex[:8]}')
env['TEMP'] = env['TMP'] = str(ROOT / '.tmp')
base = 'http://127.0.0.1:8001'
server = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'hutcam.app:app', '--host', '127.0.0.1',
                           '--port', '8001', '--no-access-log'], cwd=ROOT, env=env,
                          stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)


def wait_state(page, predicate, timeout=15):
    # Poll the resolved HTTP response, rather than treating an async JS predicate as a boolean.
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = page.request.get(base + '/api/state').json()
        if predicate(value):
            return value
        page.wait_for_timeout(100)
    raise AssertionError('Expected server state was not reached')

try:
    for _ in range(50):
        if server.poll() is not None:
            raise RuntimeError(server.stderr.read().decode())
        try:
            urllib.request.urlopen(base, timeout=1)
            break
        except OSError:
            time.sleep(.2)
    else:
        raise RuntimeError('Test server did not start')
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe', headless=True)
        context = browser.new_context(viewport={'width':1440, 'height':1100}, locale='de-DE', timezone_id='Europe/Berlin')
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(base, wait_until='networkidle')
        expect(page.locator('#connection')).to_have_text('Lokal verbunden')
        expect(page.locator('#stage-badge')).to_contain_text('TESTBILD')
        expect(page.locator('#audio-toggle')).to_be_disabled()
        expect(page.locator('#audio-toggle')).to_have_attribute('aria-pressed', 'false')
        assert page.locator('audio').get_attribute('src') is None
        identity = page.get_by_role('switch', name='Name & Titel im Bild', exact=True)
        expect(identity).to_have_attribute('aria-checked', 'false')
        expect(page.locator('.lower-third')).to_have_count(0)
        page.screenshot(path=str(OUTPUT / 'desktop.png'), full_page=True)

        # A window with a delayed event connection must preserve changes made
        # in another window. Only the changed field may be sent to the server.
        before = page.request.get(base + '/api/state').json()
        delayed = context.new_page()
        delayed.on('pageerror', lambda error: errors.append(str(error)))
        delayed.route('**/api/state', lambda route: route.fulfill(json=before))
        delayed.add_init_script('(() => { const initial = ' + json.dumps(before) + ''';
            window.EventSource = class extends EventTarget {
                constructor() {
                    super();
                    queueMicrotask(() => this.dispatchEvent(new MessageEvent('state', {data: JSON.stringify(initial)})));
                }
                close() {}
            };
        })();''')
        delayed.goto(base, wait_until='networkidle')
        expect(delayed.locator('#connection')).to_have_text('Lokal verbunden')
        assert page.request.patch(base + '/api/settings', data={'effect': 'mono'},
                                  headers={'X-Hutcam-Control': '1'}).status == 200
        with delayed.expect_request(lambda request: request.url.endswith('/api/settings')) as update:
            delayed.locator('#frame-select').select_option('lab')
        assert update.value.method == 'PATCH'
        assert update.value.post_data_json == {'frame': 'lab'}
        expect(delayed.locator('#stage')).to_have_class(re.compile('effect-mono'))
        saved = page.request.get(base + '/api/state').json()['settings']
        assert saved['effect'] == 'mono' and saved['frame'] == 'lab'
        delayed.close()
        assert page.request.put(base + '/api/settings', data=before['settings'],
                                headers={'X-Hutcam-Control': '1'}).status == 200
        expect(page.locator('#stage')).to_have_class(re.compile('effect-original'))

        # Exercise the actual local detector through the React upload flow.
        doctor = page.get_by_role('switch', name='Doktor-Modus', exact=True)
        expect(doctor).to_have_attribute('aria-checked', 'false')
        doctor.click()
        expect(doctor).to_have_attribute('aria-checked', 'true')
        expect(page.locator('#doctor-status')).to_contain_text('wartet auf Kamerabild')
        page.locator('#doctor-test-file').set_input_files(str(ROOT / 'tests/fixtures/face.png'))
        expect(page.locator('#doctor-preview-count')).to_have_text('1 Gesicht erkannt', timeout=15000)
        expect(page.locator('#doctor-preview-image')).to_be_visible()
        page.get_by_role('dialog', name='Doktor-Modus · Fototest').screenshot(path=str(OUTPUT / 'doctor-preview.png'))
        page.get_by_role('dialog', name='Doktor-Modus · Fototest').get_by_role('button', name='Schließen', exact=True).click()

        page.locator('.topbar [data-open="settings"]').click()
        page.locator('#graduate-input').fill('Martin')
        page.locator('#subtitle-input').fill('Abschlussfeier 2026')
        page.locator('#settings-form button[type="submit"]').click()
        expect(page.locator('.lower-third')).to_have_count(0)
        identity.click()
        expect(identity).to_have_attribute('aria-checked', 'true')
        expect(page.locator('#graduate-name')).to_have_text('Martin')
        page.locator('#caption-input').fill('Geschafft! <img src=x onerror=alert(1)>')
        page.locator('#caption-form button[type="submit"]').click()
        expect(page.locator('#stage-caption')).to_have_text('Geschafft! <img src=x onerror=alert(1)>')
        assert page.locator('#stage-caption img').count() == 0
        page.locator('[data-effect="retro"]').click()
        expect(page.locator('#stage')).to_have_class(re.compile('effect-retro'))

        with context.expect_page() as projector_window:
            page.locator('#projector').click()
        projector = projector_window.value
        projector.wait_for_load_state('networkidle')
        expect(projector.locator('#stage')).to_have_class(re.compile('stage-projector'))
        expect(projector.locator('#graduate-name')).to_have_text('Martin')
        identity.click()
        expect(page.locator('.lower-third')).to_have_count(0)
        expect(projector.locator('.lower-third')).to_have_count(0)
        page.reload(wait_until='networkidle')
        expect(identity).to_have_attribute('aria-checked', 'false')
        expect(page.locator('.lower-third')).to_have_count(0)
        identity.click()
        expect(projector.locator('#graduate-name')).to_have_text('Martin')
        assert projector.request.get(base + '/api/state').json()['doctor']['enabled'] is True
        # Keyboard control works directly in the projector, including after a button has focus.
        requests_from_keys = []
        projector.on('request', lambda request: requests_from_keys.append(request.url)
                     if request.method in {'POST', 'PUT', 'PATCH'} else None)
        projector.mouse.move(700, 300)
        projector.get_by_role('button', name='Anleitung öffnen', exact=True).click()
        help_dialog = projector.get_by_role('dialog', name='Anleitung & Tastenkürzel', exact=True)
        expect(help_dialog.locator('.usage-guide')).to_contain_text('Bildquelle wählen')
        help_dialog.get_by_role('button', name='Tastenkürzel', exact=True).click()
        expect(help_dialog.locator('.shortcut-list')).to_contain_text('Doktor-Modus an / aus')
        expect(help_dialog.locator('.shortcut-list')).to_contain_text('Emoji-Regen')
        projector.keyboard.press('e')
        assert not requests_from_keys, 'Shortcuts must pause in open dialogs'
        projector.keyboard.press('Escape')
        expect(help_dialog).not_to_be_visible()
        expect(projector.locator('#stage')).to_have_class(re.compile('stage-projector'))
        projector.keyboard.down('e')
        projector.keyboard.down('e')  # A held key must not retrigger the action.
        projector.keyboard.up('e')
        expect(projector.locator('.emoji-rain > span')).to_have_count(24)
        expect(page.locator('.emoji-rain > span')).to_have_count(24)
        assert sum(url.endswith('/api/party/applause') for url in requests_from_keys) == 1
        projector.keyboard.press('d')
        expect(doctor).to_have_attribute('aria-checked', 'false')
        expect(projector.locator('#toast')).to_have_text(re.compile('Doktor-Modus ausgeschaltet'))
        projector.keyboard.press('D')
        expect(doctor).to_have_attribute('aria-checked', 'true')
        expect(projector.locator('#toast')).to_have_text(re.compile('Doktor-Modus eingeschaltet'))
        projector.keyboard.press('n')
        expect(projector.locator('.lower-third')).to_have_count(0)
        expect(projector.locator('#toast')).to_have_text(re.compile('Name & Titel ausgeblendet'))
        projector.keyboard.press('n')
        expect(projector.locator('#graduate-name')).to_have_text('Martin')
        expect(projector.locator('#toast')).to_have_text(re.compile('Name & Titel eingeblendet'))
        for key, kind in [('b', 'stamp'), ('s', 'headline')]:
            projector.keyboard.press(key)
            expect(page.locator(f'[data-party-overlay="{kind}"]')).to_be_visible()
        projector.keyboard.press('x')
        expect(page.locator('[data-party-overlay]')).to_have_count(0)
        for variant in ['graduation', 'disco', 'lab', 'none']:
            projector.keyboard.press('r')
            expect(page.locator('#frame-select')).to_have_value(variant)
            expect(projector.locator('.side-frame')).to_have_count(0 if variant == 'none' else 1)
            expect(projector.locator('#toast')).to_have_text(re.compile('Filterrahmen: ' + {
                'graduation':'Doktorparty', 'disco':'Disco', 'lab':'Verrücktes Labor', 'none':'Ohne Rahmen'}[variant]))
        projector.keyboard.press('p')
        expect(page.locator('.moment-tile')).to_have_count(1)
        photo = page.request.get(base + '/api/state').json()['moments'][0]['id']
        page.request.delete(base + '/api/moments/' + photo, headers={'X-Hutcam-Control': '1'})
        expect(page.locator('.moment-tile')).to_have_count(0)
        projector.keyboard.press('f')
        expect(projector.locator('#photo-countdown')).to_be_visible()
        expect(page.locator('.moment-tile')).to_have_count(1, timeout=10000)
        photo = page.request.get(base + '/api/state').json()['moments'][0]['id']
        page.request.delete(base + '/api/moments/' + photo, headers={'X-Hutcam-Control': '1'})
        expect(page.locator('.moment-tile')).to_have_count(0)
        projector.keyboard.press('h')
        expect(help_dialog.locator('.shortcut-list')).to_be_visible()
        projector.keyboard.press('Escape')
        expect(help_dialog).not_to_be_visible()
        before_keys = len(requests_from_keys)
        projector.locator('#stage').evaluate('''el => {
            for (const options of [{ctrlKey:true}, {altKey:true}, {metaKey:true}, {isComposing:true}, {repeat:true}]) {
                el.dispatchEvent(new KeyboardEvent('keydown', {key:'e', bubbles:true, ...options}));
            }
        }''')
        assert len(requests_from_keys) == before_keys
        original_caption = page.locator('#caption-input').input_value()
        page.locator('#caption-input').press('e')
        page.locator('#caption-input').press('d')
        assert page.request.get(base + '/api/state').json()['party_effect'] is None
        assert page.request.get(base + '/api/state').json()['settings']['doctor_enabled'] is True
        page.locator('#caption-input').fill(original_caption)
        page.locator('#frame-select').select_option('graduation')
        expect(projector.locator('[data-frame="graduation"]')).to_be_visible()
        projector.screenshot(path=str(OUTPUT / 'filter-projector.png'))
        page.reload(wait_until='networkidle')
        expect(page.locator('#frame-select')).to_have_value('graduation')
        page.locator('#frame-select').select_option('none')
        page.locator('#challenge-draw').click()
        expect(projector.locator('#projector-challenge')).to_be_visible()
        page.locator('#challenge-start').click()
        expect(page.locator('#challenge-start')).to_be_disabled()
        page.locator('#confetti-button').click()
        projector.wait_for_timeout(250)
        assert projector.locator('canvas').evaluate('(c) => c.width > 300 && [...c.getContext("2d").getImageData(0,0,c.width,c.height).data].some((v,i) => i % 4 === 3 && v > 0)')
        projector.screenshot(path=str(OUTPUT / 'projector.png'))
        page.locator('#challenge-clear').click()
        expect(projector.locator('#projector-challenge')).to_have_count(0)

        page.locator('#snapshot').click()
        expect(page.locator('.moment-tile')).to_have_count(1)
        page.locator('.moment-tile').click()
        with page.expect_download() as download:
            page.locator('#moment-download').click()
        assert download.value.suggested_filename.startswith('martinsnap-')
        assert download.value.suggested_filename.endswith('.svg')
        page.locator('#moment-delete').click()
        expect(page.locator('.moment-tile')).to_have_count(0)
        page.locator('#stream-toggle').click()
        expect(page.locator('#stage')).to_have_class(re.compile('paused'))
        page.locator('#stream-toggle').click()
        page.locator('h1').click()
        page.keyboard.press('k')

        page.locator('[data-open="camera"]').click()
        page.locator('[data-source="blink"]').click()
        expect(page.locator('#login-form')).to_be_visible()
        expect(page.locator('#blink-password')).to_have_attribute('type', 'password')
        page.get_by_role('dialog', name='Bildquelle').get_by_role('button', name='Schließen', exact=True).click()
        expect(page.locator('#stream-placeholder')).to_be_visible()
        page.locator('#stream-toggle').click()
        expect(page.locator('#toast')).to_contain_text('Bitte zuerst eine Blink-Kamera verbinden.')

        def mock_login(route):
            payload = page.request.get(base + '/api/state').json()
            payload['camera']['auth'] = 'two_factor'
            route.fulfill(status=200, content_type='application/json', body=json.dumps(payload))
        page.route('**/api/blink/login', mock_login)
        page.locator('[data-open="camera"]').click()
        page.locator('#blink-email').fill('test@example.test')
        page.locator('#blink-password').fill('not-a-real-password')
        page.locator('#login-button').click()
        expect(page.locator('#verify-form')).to_be_visible()
        page.locator('#login-restart').click()
        expect(page.locator('#login-form')).to_be_visible()
        expect(page.locator('#blink-password')).to_have_value('')
        page.locator('[data-source="demo"]').click()
        page.get_by_role('dialog', name='Bildquelle').get_by_role('button', name='Schließen', exact=True).click()
        page.locator('[data-effect="original"]').click()
        page.get_by_role('button', name='Einblendung entfernen').click()
        expect(page.locator('#stage-caption')).to_have_count(0)
        page.locator('#snapshot').click()
        expect(page.locator('.moment-tile')).to_have_count(1)
        page.get_by_role('navigation', name='Hauptnavigation').get_by_role('button', name=re.compile('Galerie')).click()
        expect(page.locator('h1')).to_have_text('Galerie')
        expect(page.locator('.moment-tile')).to_have_count(1)
        page.get_by_role('navigation', name='Hauptnavigation').get_by_role('button', name='Regie', exact=True).click()
        page.screenshot(path=str(OUTPUT / 'desktop-personalized.png'), full_page=True)
        page.reload(wait_until='networkidle')
        expect(page.locator('#graduate-name')).to_have_text('Martin')

        expect(page.get_by_role('switch', name='Doktor-Modus', exact=True)).to_have_attribute('aria-checked', 'true')

        mobile = context.new_page()
        mobile.set_viewport_size({'width':390, 'height':844})
        mobile.on('pageerror', lambda error: errors.append(str(error)))
        mobile.goto(base, wait_until='networkidle')
        expect(mobile.locator('#connection')).to_have_text('Lokal verbunden')
        assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Mobile layout overflows'
        mobile.screenshot(path=str(OUTPUT / 'mobile.png'), full_page=True)
        mobile.locator('[data-open="camera"]').click()
        mobile.locator('[data-source="blink"]').click()
        expect(mobile.locator('#login-form')).to_be_visible()
        mobile.screenshot(path=str(OUTPUT / 'mobile-setup.png'))
        # New party controls share their state and countdown with the projector.
        page.request.post(base + '/api/source', data={'source': 'demo'}, headers={'X-Hutcam-Control': '1'})
        expect(page.locator('#stage-badge')).to_contain_text('TESTBILD')
        for effect in ['night', 'dream', 'comic']:
            page.locator(f'[data-effect="{effect}"]').click()
            expect(page.locator('#stage')).to_have_class(re.compile(f'effect-{effect}'))
            expect(projector.locator('#stage')).to_have_class(re.compile(f'effect-{effect}'))
        page.locator('#party-stamp').click()
        expect(page.locator('[data-party-overlay="stamp"]')).to_contain_text('BESTANDEN!')
        expect(projector.locator('[data-party-overlay="stamp"]')).to_be_visible()
        page.locator('#stage').screenshot(path=str(OUTPUT / 'party-stamp.png'))
        page.locator('#party-headline').click()
        expect(page.locator('[data-party-overlay="headline"]')).to_be_visible()
        expect(projector.locator('[data-party-overlay="headline"]')).to_have_text(page.locator('[data-party-overlay="headline"]').text_content())
        page.locator('#party-applause').click()
        expect(page.locator('.emoji-rain > span')).to_have_count(24)
        expect(projector.locator('.emoji-rain > span')).to_have_count(24)
        page.get_by_role('button', name='Effekt beenden', exact=True).click()
        expect(page.locator('.emoji-rain')).to_have_count(0)
        logo = page.get_by_role('switch', name='Blink-Logo ausblenden', exact=True)
        expect(logo).to_have_attribute('aria-checked', 'true')
        logo.click()
        expect(logo).to_have_attribute('aria-checked', 'false')
        logo.click()
        page.locator('#logo-size').select_option('14:12')
        expect(page.locator('#logo-size')).to_have_value('14:12')
        assert page.request.get(base + '/api/state').json()['settings']['logo_width'] == 14
        before = len(page.request.get(base + '/api/state').json()['moments'])
        page.locator('#party-photobooth').click()
        expect(page.locator('#photo-countdown')).to_be_visible()
        expect(projector.locator('#photo-countdown')).to_be_visible()
        expect(page.locator('#party-photobooth')).to_be_disabled()
        wait_state(page, lambda state: len(state['moments']) == before + 1 and state['photobooth']['flash_at'])
        expect(page.locator('#photo-countdown')).to_have_count(0)
        page.reload(wait_until='networkidle')
        expect(page.locator('#logo-size')).to_have_value('14:12')
        expect(page.locator('[data-effect="comic"]')).to_have_attribute('aria-pressed', 'true')
        mobile.get_by_role('dialog', name='Bildquelle').get_by_role('button', name='Schließen', exact=True).click()
        auto = page.get_by_role('switch', name='Automatische Fotos', exact=True)
        expect(auto).to_have_attribute('aria-checked', 'false')
        page.locator('#auto-photo-minutes').fill('2')
        page.locator('#auto-photo-form button[type="submit"]').click()
        assert page.request.get(base + '/api/state').json()['settings']['auto_photo_minutes'] == 2
        auto.click()
        expect(auto).to_have_attribute('aria-checked', 'true')
        expect(page.locator('#auto-photo-status')).to_contain_text('Nächstes Foto in')
        expect(mobile.get_by_role('switch', name='Automatische Fotos', exact=True)).to_have_attribute('aria-checked', 'true')
        page.reload(wait_until='networkidle')
        expect(page.locator('#auto-photo-minutes')).to_have_value('2')
        expect(auto).to_have_attribute('aria-checked', 'true')
        auto.click()
        expect(page.locator('#auto-photo-status')).to_have_text('Ausgeschaltet')
        page.locator('#auto-photo-minutes').fill('0')
        expect(page.locator('#auto-photo-form button[type="submit"]')).to_be_disabled()
        expect(auto).to_be_disabled()
        page.locator('#auto-photo-minutes').fill('7')
        auto.click()  # Switching on also applies the edited interval.
        expect(auto).to_have_attribute('aria-checked', 'true')
        assert page.request.get(base + '/api/state').json()['settings']['auto_photo_minutes'] == 7
        auto.click()
        expect(auto).to_have_attribute('aria-checked', 'false')
        assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Party controls overflow mobile'
        mobile.screenshot(path=str(OUTPUT / 'mobile-party.png'), full_page=True)
        # Select real effect photos in the UI and exercise the server's actual renderer.
        expect(page.locator('#photo-mode')).to_have_value('original')
        page.locator('#photo-mode').select_option('effects')
        expect(mobile.locator('#photo-mode')).to_have_value('effects')
        page.reload(wait_until='networkidle')
        expect(page.locator('#photo-mode')).to_have_value('effects')
        page.locator('#frame-select').select_option('graduation')
        page.locator('[data-effect="mono"]').click()
        page.locator('#caption-input').fill('Geschafft! Grüße, Doktor!')
        page.locator('#caption-form button[type="submit"]').click()
        before_photos = len(page.request.get(base + '/api/state').json()['moments'])
        with page.expect_response(lambda response: response.url.endswith('/api/moments') and response.request.method == 'POST', timeout=45000) as captured:
            page.locator('#snapshot').click()
        assert captured.value.status == 200, captured.value.text()
        captured_id = captured.value.json()['id']
        effect_photo = next(photo for photo in page.request.get(base + '/api/state').json()['moments'] if photo['id'] == captured_id)
        assert effect_photo['mode'] == 'effects' and effect_photo['ext'] == 'jpg', effect_photo
        image_bytes = page.request.get(base + '/api/moments/' + effect_photo['id']).body()
        (OUTPUT / 'effect-photo-demo.jpg').write_bytes(image_bytes)
        image = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
        assert image.shape == (720, 1280, 3)
        expect(page.locator('.moment-tile').first).to_contain_text('Mit Effekten')
        previous_ids = {photo['id'] for photo in page.request.get(base + '/api/state').json()['moments']}
        page.locator('#party-stamp').click()
        page.locator('#party-photobooth').click()
        expect(page.locator('#photo-mode')).to_be_disabled()
        finished = wait_state(page, lambda state: any(photo['id'] not in previous_ids for photo in state['moments'])
                              and state['photobooth']['flash_at'] and not state['photobooth'].get('capturing'), timeout=45)
        stamped_photo = next(photo for photo in finished['moments'] if photo['id'] not in previous_ids)
        assert stamped_photo['mode'] == 'effects'
        stamp_bytes = page.request.get(base + '/api/moments/' + stamped_photo['id'] + '?download=true').body()
        (OUTPUT / 'effect-photo-booth.jpg').write_bytes(stamp_bytes)
        stamp_image = cv2.imdecode(np.frombuffer(stamp_bytes, np.uint8), cv2.IMREAD_COLOR).astype(int)
        assert np.count_nonzero((stamp_image[:, :, 2] > stamp_image[:, :, 1] * 1.8) & (stamp_image[:, :, 2] > 65)) > 30000
        expect(page.locator('#photo-mode')).to_be_enabled()
        page.locator('#photo-mode').select_option('original')
        with page.expect_response(lambda response: response.url.endswith('/api/moments') and response.request.method == 'POST') as original:
            page.locator('#snapshot').click()
        assert original.value.status == 200
        original_id = original.value.json()['id']
        original_photo = next(photo for photo in page.request.get(base + '/api/state').json()['moments'] if photo['id'] == original_id)
        assert original_photo['mode'] == 'original' and original_photo['ext'] == 'svg'
        page.locator('#frame-select').select_option('none')
        page.get_by_role('button', name='Einblendung entfernen', exact=True).click()
        # Real HTML audio playback and controls, with synthetic media only.
        audio_file = OUTPUT / 'browser-test-tone.mp3'
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-y', '-hide_banner', '-loglevel', 'error',
                        '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=24000', '-t', '60',
                        '-c:a', 'libmp3lame', '-b:a', '64k', str(audio_file)], check=True,
                       timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
        audio_state = page.request.get(base + '/api/state').json()
        audio_state['source'] = 'blink'
        audio_state['settings'].update({'graduate': 'Unser Absolvent', 'subtitle': 'Master of Hutastrophe',
                                        'show_identity': True})
        audio_state['camera'].update({'status': 'live', 'auth': 'connected', 'selected': 'Testkamera',
                                     'audio': {'status': 'idle', 'message': None, 'generation': 1, 'listeners': 0}})
        audio_requests = []
        fail_audio = [False]
        def route_audio(route):
            audio_requests.append(route.request.url)
            if fail_audio[0]:
                route.fulfill(status=503, body='No audio')
            else:
                route.fulfill(content_type='audio/mpeg', body=audio_file.read_bytes())
        def prepare_audio(window):
            window.on('pageerror', lambda error: errors.append(str(error)))
            window.route('**/api/state', lambda route: route.fulfill(json=audio_state))
            window.route('**/api/events', lambda route: route.fulfill(content_type='text/event-stream',
                         body='event: state\ndata: ' + json.dumps(audio_state) + '\n\n'))
            window.route('**/api/stream.mjpeg', lambda route: route.fulfill(content_type='image/png',
                         body=(ROOT / 'tests/fixtures/face.png').read_bytes()))
            window.route('**/api/audio.mp3?*', route_audio)
        listening = context.new_page()
        prepare_audio(listening)
        listening.goto(base, wait_until='domcontentloaded')
        expect(listening.locator('#audio-toggle')).to_be_enabled()
        assert not audio_requests
        listening.locator('#audio-toggle').click()
        listening.wait_for_function('() => document.querySelector("audio").currentTime > 0.15')
        expect(listening.locator('.audio-status')).to_have_text('Kameraton aktiv')
        listening.get_by_role('slider', name='Lautstärke').fill('35')
        assert listening.locator('audio').evaluate('(a) => a.volume') == .35
        muted_projector = context.new_page()
        prepare_audio(muted_projector)
        muted_projector.goto(base + '/?display=1', wait_until='domcontentloaded')
        expect(muted_projector.locator('#audio-toggle')).to_have_attribute('aria-pressed', 'false')
        assert muted_projector.locator('audio').get_attribute('src') is None
        listening.locator('#audio-toggle').click()
        assert listening.locator('audio').get_attribute('src') is None
        listening.reload(wait_until='domcontentloaded')
        expect(listening.locator('#audio-toggle')).to_have_attribute('aria-pressed', 'false')
        expect(listening.get_by_role('slider', name='Lautstärke')).to_have_value('35')
        fail_audio[0] = True
        listening.locator('#audio-toggle').click()
        expect(listening.get_by_role('button', name='Ton starten', exact=True)).to_be_visible()
        fail_audio[0] = False
        listening.get_by_role('button', name='Ton starten', exact=True).click()
        listening.wait_for_function('() => document.querySelector("audio").currentTime > 0.15')
        listening.set_viewport_size({'width':390, 'height':844})
        assert listening.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Audio controls overflow mobile'
        listening.screenshot(path=str(OUTPUT / 'audio-mobile.png'), full_page=True)
        muted_projector.mouse.move(700, 300)
        muted_projector.locator('#audio-toggle').click()
        muted_projector.wait_for_function('() => document.querySelector("audio").currentTime > 0.15')
        expect(muted_projector.locator('#graduate-name')).to_have_text('Unser Absolvent')
        expect(muted_projector.locator('.lower-third p')).to_have_text('Master of Hutastrophe')
        title_box = muted_projector.locator('.lower-third').bounding_box()
        audio_box = muted_projector.locator('.stage-tools').bounding_box()
        assert audio_box['y'] + audio_box['height'] < title_box['y'], 'Audio panel covers name and title'
        assert audio_box['width'] < 200 and audio_box['height'] < 60, 'Projector toolbar is too prominent'
        expect(muted_projector.get_by_role('slider', name='Lautstärke')).to_have_count(0)
        muted_projector.mouse.move(701, 300)
        muted_projector.get_by_role('button', name='Audioeinstellungen', exact=True).click()
        expect(muted_projector.get_by_role('slider', name='Lautstärke')).to_be_visible()
        muted_projector.get_by_role('slider', name='Lautstärke').fill('20')
        assert muted_projector.locator('audio').evaluate('(a) => a.volume') == .2
        muted_projector.keyboard.press('Escape')
        expect(muted_projector.get_by_role('slider', name='Lautstärke')).to_have_count(0)
        expect(muted_projector.locator('#stage')).to_have_class(re.compile('stage-projector'))
        muted_projector.locator('#stage').click(position={'x':700, 'y':400})
        muted_projector.get_by_role('button', name='Audioeinstellungen', exact=True).click()
        expect(muted_projector.get_by_role('slider', name='Lautstärke')).to_be_visible()
        muted_projector.locator('#stage').click(position={'x':700, 'y':400})
        expect(muted_projector.get_by_role('slider', name='Lautstärke')).to_have_count(0)
        # A stationary pointer over the toolbar must not keep it visible.
        muted_projector.mouse.move(audio_box['x'] + audio_box['width'] / 2,
                                   audio_box['y'] + audio_box['height'] / 2)
        expect(muted_projector.locator('.stage-tools')).to_have_attribute('data-awake', 'false', timeout=5000)
        muted_projector.wait_for_function('() => getComputedStyle(document.querySelector(".stage-tools")).opacity === "0"')
        muted_projector.screenshot(path=str(OUTPUT / 'audio-projector.png'))
        # Hidden controls remain reachable with Tab and become visible for keyboard users.
        for _ in range(6):
            muted_projector.keyboard.press('Tab')
            if muted_projector.locator('.stage-tools').evaluate('(el) => el.contains(document.activeElement)'):
                break
        assert muted_projector.locator('.stage-tools').evaluate('(el) => el.contains(document.activeElement)')
        muted_projector.wait_for_function('() => getComputedStyle(document.querySelector(".stage-tools")).opacity === "1"')
        muted_projector.keyboard.press('Escape')
        expect(muted_projector.locator('#stage')).not_to_have_class(re.compile('stage-projector'))
        listening.close()
        muted_projector.close()
        assert not errors, errors
        print('React UI passed: doctor toggle, real face photo, desktop, mobile, projector sync, confetti, safe text, snapshots, download, gallery, 2FA UI, party tricks, new looks, logo controls, synchronized photobooth, automatic photo interval and toggle.')
        print('Audio passed: default off, actual MP3 playback, volume, independent projector, reload, failure, retry, mobile layout.')
        print('Name and title passed: default hidden, shared toggle, saved text, reload persistence, visible camera and projector panels.')
        print('Keyboard and help passed: projector actions, held keys, modifier guards, editing guards, modal Escape, guide, shared filters and compact fading audio toolbar.')
        print('Effect photos passed: shared/persistent selection, actual snapshot JPEG, actual photobooth JPEG with stamp, original mode restored, gallery marker and download.')
        print('Concurrent settings passed: delayed window sends only its changed field and preserves the other window\'s effect.')
        print('Screenshots: test-results/desktop.png, mobile.png, projector.png, audio-mobile.png, audio-projector.png')
        browser.close()
finally:
    server.kill()
    server.wait(timeout=10)
    server.stderr.close()
