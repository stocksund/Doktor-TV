"""Read optional local Blink credentials without exposing file contents in errors."""
import tomllib


class CredentialConfigError(Exception):
    pass


def load_blink_credentials(path):
    try:
        with path.open('rb') as config_file:
            config = tomllib.load(config_file)
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        raise CredentialConfigError(
            'Blink-Konfiguration konnte nicht gelesen werden. blink.local.toml prüfen.'
        ) from None

    username = config.get('username', '')
    password = config.get('password', '')
    if not isinstance(username, str) or not isinstance(password, str):
        raise CredentialConfigError('In blink.local.toml müssen E-Mail und Passwort Texte sein.')
    username = username.strip()
    if not username and not password:
        return None
    if not (3 <= len(username) <= 254 and 1 <= len(password) <= 512):
        raise CredentialConfigError('E-Mail und Passwort in blink.local.toml vollständig eintragen.')
    return username, password
