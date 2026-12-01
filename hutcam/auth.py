"""Use Blink OAuth v2 consistently when renewing a remembered device session."""
from blinkpy import api
from blinkpy.auth import Auth, LoginError, TokenRefreshFailed


class DeviceAuth(Auth):
    async def _process_token_data(self, token_data):
        await super()._process_token_data(token_data)
        # Refresh tokens can rotate before camera setup completes. Persist them
        # immediately so a later camera/network failure cannot lose the new token.
        if self.callback is not None:
            self.callback()

    async def _oauth_login_flow(self):
        if not self.data.get('username') or not self.data.get('password'):
            raise LoginError('Gespeicherte Anmeldung muss erneut bestätigt werden.')
        return await super()._oauth_login_flow()

    async def refresh_tokens(self, refresh=False):
        if refresh and self.refresh_token:
            self.is_errored = True
            result = await api.oauth_refresh_token(self, self.refresh_token, self.hardware_id)
            if not result:
                raise TokenRefreshFailed('Blink-Sitzung konnte nicht erneuert werden.')
            await self._process_token_data(result)
            self.is_errored = False
            return True
        return await super().refresh_tokens(refresh=refresh)
