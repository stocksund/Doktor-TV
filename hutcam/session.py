"""Persist only reusable Blink tokens and device identifiers, never passwords or OTPs."""
import contextlib
import ctypes
import json
import os
from pathlib import Path
import tempfile
from uuid import UUID


FIELDS = {'username', 'token', 'refresh_token', 'hardware_id', 'expires_in', 'expiration_date',
          'host', 'region_id', 'client_id', 'account_id', 'user_id', 'uid', 'device_id'}
WINDOWS_HEADER = b'DOKTOR-TV-DPAPI-1\n'
PLAIN_HEADER = b'DOKTOR-TV-JSON-1\n'


class SessionCacheError(Exception):
    pass


def _windows_protect(data, *, decrypt=False):
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [('size', wintypes.DWORD), ('data', ctypes.POINTER(ctypes.c_ubyte))]

    buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    source = Blob(len(data), buffer)
    target = Blob()
    crypt = ctypes.WinDLL('crypt32', use_last_error=True)
    function = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    function.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                         ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    function.restype = wintypes.BOOL
    if not function(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(target)):
        raise OSError('Windows-Sitzungsschutz nicht verfügbar.')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    try:
        return ctypes.string_at(target.data, target.size)
    finally:
        ctypes.memset(target.data, 0, target.size)
        kernel.LocalFree(target.data)


class SessionCache:
    def __init__(self, path):
        self.path = Path(path)

    def exists(self):
        return self.path.is_file()

    def load(self, username=None):
        try:
            with self.path.open('rb') as source:
                payload = source.read(65_537)
            if len(payload) > 65_536:
                raise ValueError()
            if payload.startswith(WINDOWS_HEADER) and os.name == 'nt':
                raw = _windows_protect(payload[len(WINDOWS_HEADER):], decrypt=True)
            elif payload.startswith(PLAIN_HEADER) and os.name != 'nt':
                raw = payload[len(PLAIN_HEADER):]
            else:
                raise ValueError()
            attributes = json.loads(raw)
            if not isinstance(attributes, dict):
                raise ValueError()
            attributes = {key: value for key, value in attributes.items() if key in FIELDS}
            if not self._valid(attributes):
                raise ValueError()
            if username and attributes['username'].casefold() != username.strip().casefold():
                return None
            return attributes
        except FileNotFoundError:
            return None
        except (OSError, ValueError, TypeError):
            raise SessionCacheError('Gespeicherte Blink-Anmeldung konnte nicht gelesen werden. Bitte erneut anmelden oder Gerät vergessen.') from None

    @staticmethod
    def _valid(attributes):
        if not all(isinstance(attributes.get(key), str) and attributes[key] for key in ('username', 'refresh_token', 'hardware_id')):
            return False
        if not all(value is None or type(value) in (str, int, float) for value in attributes.values()):
            return False
        try:
            UUID(attributes['hardware_id'])
        except (ValueError, TypeError):
            return False
        return True

    def save(self, attributes):
        values = {key: value for key, value in attributes.items() if key in FIELDS}
        if not self._valid(values):
            return False
        temporary = None
        try:
            raw = json.dumps(values, allow_nan=False).encode('utf-8')
            payload = WINDOWS_HEADER + _windows_protect(raw) if os.name == 'nt' else PLAIN_HEADER + raw
            self.path.parent.mkdir(parents=True, exist_ok=True)
            descriptor, temporary = tempfile.mkstemp(prefix='.blink-session-', dir=self.path.parent)
            with os.fdopen(descriptor, 'wb') as destination:
                destination.write(payload)
                destination.flush()
                os.fsync(destination.fileno())
            os.replace(temporary, self.path)
            if os.name != 'nt':
                os.chmod(self.path, 0o600)
            return True
        except (OSError, ValueError, TypeError):
            raise SessionCacheError('Blink ist verbunden, aber die Anmeldung konnte nicht für den nächsten Start gespeichert werden.') from None
        finally:
            if temporary:
                with contextlib.suppress(OSError):
                    Path(temporary).unlink(missing_ok=True)

    def forget(self):
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            raise SessionCacheError('Gespeicherte Blink-Anmeldung konnte nicht gelöscht werden.') from None
