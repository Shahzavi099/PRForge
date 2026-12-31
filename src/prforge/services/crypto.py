from cryptography.fernet import Fernet

from prforge.config.settings import settings


def _fernet():
    if not settings.token_encryption_key:
        raise ValueError("TOKEN_ENCRYPTION_KEY is not set")
    return Fernet(settings.token_encryption_key)


def encrypt(token: str) -> str:
    f = _fernet()
    return f.encrypt(token.encode()).decode()


def decrypt(encrypted_token: str) -> str:
    f = _fernet()
    return f.decrypt(encrypted_token.encode()).decode()
