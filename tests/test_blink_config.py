import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from blinkpy.auth import BlinkTwoFARequiredError
from fastapi.testclient import TestClient

from hutcam.app import create_app
from hutcam.config import CredentialConfigError, load_blink_credentials


@pytest.mark.parametrize('contents', [None, "username = ''\npassword = ''\n"])
def test_missing_or_empty_account_keeps_demo(tmp_path, contents):
    if contents is not None:
        (tmp_path / 'blink.local.toml').write_text(contents, encoding='utf-8')
    app = create_app(tmp_path)
    with TestClient(app) as client:
        async def wait_for_login():
            await app.state.blink_login
        client.portal.call(wait_for_login)
        state = client.get('/api/state').json()
        assert state['source'] == 'demo'
        assert state['camera']['auth'] == 'disconnected'


@pytest.mark.parametrize('contents', [
    "username = 'fake@example.test'\npassword = ",
    "username = 123\npassword = 'private-test-password'",
    "username = 'fake@example.test'\npassword = ''",
])
def test_invalid_config_does_not_expose_contents(tmp_path, contents):
    path = tmp_path / 'blink.local.toml'
    path.write_text(contents, encoding='utf-8')
    with pytest.raises(CredentialConfigError) as error:
        load_blink_credentials(path)
    assert 'fake@example.test' not in str(error.value)
    assert 'private-test-password' not in str(error.value)
    app = create_app(tmp_path)
    with TestClient(app) as client:
        async def wait_for_login():
            await app.state.blink_login
        client.portal.call(wait_for_login)
        response = client.get('/api/state')
        assert response.json()['source'] == 'blink'
        assert 'blink.local.toml' in response.json()['camera']['message']
        assert 'private-test-password' not in response.text


@pytest.mark.parametrize('result', ['connected', 'two_factor', 'failed'])
def test_startup_account_login_and_two_factor(tmp_path, monkeypatch, result):
    (tmp_path / 'blink.local.toml').write_text(
        "username = '  fake@example.test  '\npassword = 'private\\test#password'\n",
        encoding='utf-8',
    )
    fake = SimpleNamespace(
        start=AsyncMock(return_value=result != 'failed',
                        side_effect=BlinkTwoFARequiredError if result == 'two_factor' else None),
        send_2fa_code=AsyncMock(return_value=True), cameras={},
    )
    monkeypatch.setattr('hutcam.blink.Blink', lambda **kwargs: fake)
    app = create_app(tmp_path)
    with TestClient(app) as client:
        async def wait_for_login():
            await app.state.blink_login
        client.portal.call(wait_for_login)
        response = client.get('/api/state')
        assert response.json()['source'] == 'blink'
        assert 'fake@example.test' not in response.text
        assert 'private' not in response.text
        assert client.get('/data/blink.local.toml').status_code == 404
        assert client.get('/blink.local.toml').status_code == 404
        fake.start.assert_awaited_once()
        expected_auth = 'disconnected' if result == 'failed' else result
        assert response.json()['camera']['auth'] == expected_auth
        if result == 'failed':
            assert app.state.party.bridge.session is None
            assert 'fehlgeschlagen' in response.json()['camera']['message']
        else:
            assert fake.auth.login_attributes['username'] == 'fake@example.test'
            assert fake.auth.login_attributes['password'] == r'private\test#password'
        if result == 'two_factor':
            verified = client.post('/api/blink/verify', json={'code': '123456'},
                                   headers={'X-Hutcam-Control': '1'})
            assert verified.json()['camera']['auth'] == 'connected'
            fake.send_2fa_code.assert_awaited_once_with('123456')
        session = app.state.party.bridge.session
    assert app.state.party.bridge.session is None
    if session:
        assert session.closed


def test_pending_startup_login_keeps_server_available_and_cleans_up(tmp_path, monkeypatch):
    (tmp_path / 'blink.local.toml').write_text(
        "username = 'fake@example.test'\npassword = 'private-test-password'\n",
        encoding='utf-8',
    )
    async def pending_login():
        await asyncio.Event().wait()
    fake = SimpleNamespace(start=pending_login, cameras={})
    monkeypatch.setattr('hutcam.blink.Blink', lambda **kwargs: fake)
    app = create_app(tmp_path)
    with TestClient(app) as client:
        state = client.get('/api/state').json()
        assert state['camera']['auth'] == 'connecting'
        session = app.state.party.bridge.session
        assert not session.closed
    assert app.state.blink_login.cancelled()
    assert session.closed
