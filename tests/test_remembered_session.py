import asyncio
import os
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from blinkpy.auth import LoginError, TokenRefreshFailed

from hutcam.app import create_app
from hutcam.auth import DeviceAuth
from hutcam.blink import BlinkBridge
from hutcam.session import SessionCache, SessionCacheError, WINDOWS_HEADER


CONTROL = {'X-Hutcam-Control': '1'}


def session_data(username='fake@example.test'):
    return {'username': username, 'token': 'private-access', 'refresh_token': 'private-refresh',
            'hardware_id': str(uuid4()), 'expires_in': 3600,
            'expiration_date': time.time() + 3600, 'host': 'rest-e001.immedia-semi.com',
            'region_id': 'rest-e001', 'account_id': 1}


def test_session_roundtrip_excludes_password_code_and_oauth_state(tmp_path):
    cache = SessionCache(tmp_path / 'blink-session.dat')
    attrs = session_data()
    assert cache.save(attrs | {'password': 'private-password', 'code': '123456',
                              '_oauth_csrf_token': 'private-csrf'})
    assert cache.load() == attrs
    assert cache.load('FAKE@example.test') == attrs
    assert cache.load('different@example.test') is None
    raw = cache.path.read_bytes()
    assert b'private-password' not in raw and b'123456' not in raw and b'private-csrf' not in raw
    if os.name == 'nt':
        assert raw.startswith(WINDOWS_HEADER)
        assert b'private-refresh' not in raw and b'fake@example.test' not in raw
    else:
        assert cache.path.stat().st_mode & 0o777 == 0o600
    cache.forget()
    assert cache.load() is None


def test_invalid_cache_and_atomic_write_errors_never_expose_secrets(tmp_path, monkeypatch):
    cache = SessionCache(tmp_path / 'blink-session.dat')
    cache.path.write_bytes(b'corrupt-private-token')
    with pytest.raises(SessionCacheError) as error:
        cache.load()
    assert 'private-token' not in str(error.value)
    attrs = session_data()
    assert cache.save(attrs)
    before = cache.path.read_bytes()
    def fail(*args):
        raise OSError('private-token')
    monkeypatch.setattr('hutcam.session.os.replace', fail)
    with pytest.raises(SessionCacheError) as error:
        cache.save(attrs | {'refresh_token': 'replacement-token'})
    assert 'private-token' not in str(error.value)
    assert cache.path.read_bytes() == before
    assert list(tmp_path.glob('.blink-session-*')) == []


@pytest.mark.skipif(os.name != 'nt', reason='Windows DPAPI test')
def test_windows_encryption_failure_never_writes_plaintext(tmp_path, monkeypatch):
    cache = SessionCache(tmp_path / 'blink-session.dat')
    def fail(*args, **kwargs):
        raise OSError('private-secret')
    monkeypatch.setattr('hutcam.session._windows_protect', fail)
    with pytest.raises(SessionCacheError) as error:
        cache.save(session_data())
    assert 'private-secret' not in str(error.value)
    assert not cache.exists()


@pytest.fixture
def oauth(monkeypatch):
    class FakeBlink:
        def __init__(self, **kwargs):
            self.cameras = {}
        async def start(self):
            try:
                await self.auth.startup()
            except (LoginError, TokenRefreshFailed):
                return False
            return True
        async def send_2fa_code(self, code):
            return await self.auth.complete_2fa_login(code)
    monkeypatch.setattr('hutcam.blink.Blink', FakeBlink)
    functions = {
        'oauth_authorize_request': True,
        'oauth_get_signin_page': 'private-csrf',
        'oauth_signin': '2FA_REQUIRED',
        'oauth_verify_2fa': True,
        'oauth_get_authorization_code': 'private-oauth-code',
        'oauth_exchange_code_for_token': {'access_token': 'private-access', 'refresh_token': 'private-refresh', 'expires_in': 3600},
        'oauth_refresh_token': {'access_token': 'renewed-access', 'refresh_token': 'renewed-refresh', 'expires_in': 3600},
    }
    mocks = {}
    for name, value in functions.items():
        mocks[name] = AsyncMock(return_value=value)
        monkeypatch.setattr('blinkpy.api.' + name, mocks[name])
    monkeypatch.setattr(DeviceAuth, 'get_tier_info', AsyncMock(return_value={'tier': 'rest-e001', 'account_id': 1}))
    return mocks


def finish_login(client):
    async def finish():
        await client.app.state.blink_login
    client.portal.call(finish)


def test_one_time_verification_restores_without_password_and_forget_removes_cache(tmp_path, oauth):
    credentials = tmp_path / 'blink.local.toml'
    credentials.write_text("username = 'fake@example.test'\npassword = 'private-password'\n", encoding='utf-8')
    cache = SessionCache(tmp_path / 'blink-session.dat')
    with TestClient(create_app(tmp_path)) as client:
        finish_login(client)
        assert client.get('/api/state').json()['camera']['auth'] == 'two_factor'
        assert not cache.exists()  # Never persist an unconfirmed login.
        response = client.post('/api/blink/verify', json={'code': '123456'}, headers=CONTROL)
        assert response.status_code == 200
        assert response.json()['camera']['remembered'] is True
        assert response.json()['camera']['remember_error'] is None
        device = cache.load()['hardware_id']
        assert 'password' not in cache.load()
        assert client.get('/data/blink-session.dat').status_code == 404
        assert client.get('/blink-session.dat').status_code == 404
        for secret in ('private-password', 'private-refresh', 'private-access', device):
            assert secret not in client.get('/api/state').text
        assert client.post('/api/blink/disconnect', headers=CONTROL).status_code == 200
        assert cache.exists()  # Disconnecting is distinct from forgetting the device.
    credentials.unlink()
    with TestClient(create_app(tmp_path)) as client:
        finish_login(client)
        state = client.get('/api/state').json()
        assert state['source'] == 'blink'
        assert state['camera']['auth'] == 'connected'
        oauth['oauth_signin'].assert_awaited_once()
        oauth['oauth_verify_2fa'].assert_awaited_once()
        assert oauth['oauth_refresh_token'].await_args.args[1:] == ('private-refresh', device)
        assert cache.load()['hardware_id'] == device
        assert cache.load()['refresh_token'] == 'renewed-refresh'
        assert client.post('/api/blink/forget').status_code == 403
        assert cache.exists()
        response = client.post('/api/blink/forget', headers=CONTROL)
        assert response.status_code == 200
        assert response.json()['camera']['auth'] == 'disconnected'
        assert response.json()['camera']['remembered'] is False
        assert not cache.exists()
    assert not cache.exists()  # Shutdown must not recreate a forgotten session.
    with TestClient(create_app(tmp_path)) as client:
        finish_login(client)
        assert client.get('/api/state').json()['source'] == 'demo'


def test_token_renewal_uses_oauth_v2_and_saves_rotated_tokens(tmp_path, oauth, monkeypatch):
    cache = SessionCache(tmp_path / 'blink-session.dat')
    cache.save(session_data())
    async def run():
        bridge = BlinkBridge(lambda: None, session_cache=cache)
        await bridge.connect()
        try:
            oauth['oauth_refresh_token'].return_value = {'access_token': 'runtime-access', 'refresh_token': 'runtime-refresh', 'expires_in': 3600}
            auth = bridge.blink.auth
            auth.expiration_date = time.time() - 10
            monkeypatch.setattr(bridge.session, 'get', AsyncMock(return_value=SimpleNamespace(status=200)))
            await auth.query(url='https://example.test', headers={'Authorization': 'Bearer old'}, json_resp=False)
            assert cache.load()['refresh_token'] == 'runtime-refresh'
            assert auth.token == 'runtime-access'
            assert oauth['oauth_signin'].await_count == 0
        finally:
            await bridge.disconnect()
    asyncio.run(run())


def test_cached_account_is_not_reused_for_a_different_login(tmp_path, monkeypatch):
    cache = SessionCache(tmp_path / 'blink-session.dat')
    original = session_data()
    cache.save(original)
    fake = SimpleNamespace(start=AsyncMock(return_value=True), cameras={})
    monkeypatch.setattr('hutcam.blink.Blink', lambda **kwargs: fake)
    async def run():
        bridge = BlinkBridge(lambda: None, session_cache=cache)
        await bridge.connect('different@example.test', 'different-password')
        assert fake.auth.refresh_token is None
        assert fake.auth.hardware_id != original['hardware_id']
        assert fake.auth.data['username'] == 'different@example.test'
        await bridge.disconnect()
    asyncio.run(run())


def test_corrupt_session_reports_safe_error_without_crashing_startup(tmp_path):
    (tmp_path / 'blink-session.dat').write_bytes(b'private-token-is-not-a-session')
    with TestClient(create_app(tmp_path)) as client:
        finish_login(client)
        response = client.get('/api/state')
        assert response.status_code == 200
        assert response.json()['camera']['auth'] == 'disconnected'
        assert 'private-token' not in response.text
        assert 'erneut anmelden' in response.json()['camera']['message']
        assert client.post('/api/blink/forget', headers=CONTROL).status_code == 200


def test_expired_session_requires_fresh_login_without_losing_saved_identity(tmp_path, oauth):
    cache = SessionCache(tmp_path / 'blink-session.dat')
    attributes = session_data()
    cache.save(attributes)
    oauth['oauth_refresh_token'].return_value = None
    with TestClient(create_app(tmp_path)) as client:
        finish_login(client)
        response = client.get('/api/state')
        assert response.json()['camera']['auth'] == 'disconnected'
        assert 'erneut anmelden' in response.json()['camera']['message']
        assert cache.load()['hardware_id'] == attributes['hardware_id']
        assert oauth['oauth_signin'].await_count == 0  # No password is ever guessed or persisted.


def test_rotated_token_survives_camera_setup_failure(tmp_path, oauth, monkeypatch):
    cache = SessionCache(tmp_path / 'blink-session.dat')
    attributes = session_data()
    cache.save(attributes)
    class FailingSetup:
        def __init__(self, **kwargs):
            self.cameras = {}
        async def start(self):
            await self.auth.startup()
            raise OSError('Camera setup unavailable')
    monkeypatch.setattr('hutcam.blink.Blink', FailingSetup)
    with TestClient(create_app(tmp_path)) as client:
        finish_login(client)
        assert client.get('/api/state').json()['camera']['auth'] == 'disconnected'
        assert cache.load()['refresh_token'] == 'renewed-refresh'
        assert cache.load()['hardware_id'] == attributes['hardware_id']


def test_wrong_confirmation_code_is_not_remembered(tmp_path, oauth):
    (tmp_path / 'blink.local.toml').write_text(
        "username = 'fake@example.test'\npassword = 'private-password'\n", encoding='utf-8')
    oauth['oauth_verify_2fa'].return_value = False
    with TestClient(create_app(tmp_path)) as client:
        finish_login(client)
        response = client.post('/api/blink/verify', json={'code': '123456'}, headers=CONTROL)
        assert response.status_code == 409
        assert client.get('/api/state').json()['camera']['auth'] == 'two_factor'
        assert not (tmp_path / 'blink-session.dat').exists()


def test_session_write_failure_keeps_camera_connected_and_reports_warning(tmp_path, oauth, monkeypatch):
    cache = SessionCache(tmp_path / 'blink-session.dat')
    cache.save(session_data())
    def fail(*args):
        raise SessionCacheError('Anmeldung konnte nicht gespeichert werden.')
    monkeypatch.setattr(SessionCache, 'save', fail)
    with TestClient(create_app(tmp_path)) as client:
        finish_login(client)
        state = client.get('/api/state').json()
        assert state['camera']['auth'] == 'connected'
        assert 'nicht gespeichert' in state['camera']['remember_error']
