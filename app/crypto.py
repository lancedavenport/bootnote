"""
Server-side encryption at rest using Fernet.
Key derived from ENCRYPTION_KEY env var via PBKDF2.
Gracefully degrades: no key → no encryption.
"""
import os
import base64
import hashlib
from cryptography.fernet import Fernet, InvalidToken

_fernet: Fernet | None = None
_initialized = False


def _get_fernet() -> Fernet | None:
    global _fernet, _initialized
    if _initialized:
        return _fernet
    _initialized = True

    key = os.environ.get("ENCRYPTION_KEY", "").strip()
    if not key:
        return None

    derived = hashlib.pbkdf2_hmac("sha256", key.encode(), b"bootnote-salt-v1", 100_000)
    _fernet = Fernet(base64.urlsafe_b64encode(derived))
    return _fernet


def encrypt(plaintext: str) -> str:
    f = _get_fernet()
    return f.encrypt(plaintext.encode()).decode() if f else plaintext


def decrypt(ciphertext: str) -> str:
    f = _get_fernet()
    if not f:
        return ciphertext
    try:
        return f.decrypt(ciphertext.encode()).decode()
    except (InvalidToken, Exception):
        return ciphertext  # Not encrypted or wrong key — return as-is
