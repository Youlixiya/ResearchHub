"""AES-GCM encryption for storing sensitive tokens in the database."""

import base64
import hashlib
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import settings

_SALT = b"researchhub-autodl-token-v1"


def _derive_key() -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        settings.jwt_secret_key.encode(),
        _SALT,
        iterations=100_000,
        dklen=32,
    )


def encrypt_token(plaintext: str) -> str:
    key = _derive_key()
    nonce = os.urandom(12)
    aesgcm = AESGCM(key)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode(), None)
    return base64.b64encode(nonce + ciphertext).decode()


def decrypt_token(encoded: str) -> str:
    key = _derive_key()
    raw = base64.b64decode(encoded)
    nonce, ciphertext = raw[:12], raw[12:]
    aesgcm = AESGCM(key)
    return aesgcm.decrypt(nonce, ciphertext, None).decode()
