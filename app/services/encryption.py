import base64
import hashlib

from cryptography.fernet import Fernet


def _fernet(secret_key: str) -> Fernet:
    digest = hashlib.sha256(secret_key.encode("utf-8")).digest()
    key = base64.urlsafe_b64encode(digest)
    return Fernet(key)


def encrypt_secret(plain: str, secret_key: str) -> str:
    if not plain:
        return ""
    return _fernet(secret_key).encrypt(plain.encode("utf-8")).decode("utf-8")


def decrypt_secret(token: str, secret_key: str) -> str:
    if not token:
        return ""
    return _fernet(secret_key).decrypt(token.encode("utf-8")).decode("utf-8")
