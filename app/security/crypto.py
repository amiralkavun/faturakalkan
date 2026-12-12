"""Fernet (AES-128-CBC + HMAC-SHA256) ile hassas veri şifreleme (G10, G11)."""
from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app


def _fernet() -> Fernet:
    return Fernet(current_app.config["FERNET_KEY"].encode())


def encrypt_bytes(data: bytes) -> bytes:
    return _fernet().encrypt(data)


def decrypt_bytes(token: bytes) -> bytes:
    return _fernet().decrypt(token)


def encrypt_str(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    return encrypt_bytes(value.encode("utf-8")).decode("ascii")


def decrypt_str(token: str | None) -> str | None:
    if not token:
        return None
    try:
        return decrypt_bytes(token.encode("ascii")).decode("utf-8")
    except InvalidToken:
        # Anahtar değişmiş veya veri bozulmuş: içeriği göstermeyiz.
        return None


def mask(value: str | None, visible: int = 4) -> str:
    """Abone numarası gibi değerleri ekranda maskeler: ******1234"""
    if not value:
        return "-"
    return "•" * max(len(value) - visible, 0) + value[-visible:]
