"""TOTP tabanlı iki faktörlü doğrulama (G4). Google Authenticator uyumlu."""
from __future__ import annotations

import base64
import io

import pyotp
import qrcode

ISSUER = "FaturaKalkan"


def new_secret() -> str:
    return pyotp.random_base32()


def provisioning_uri(secret: str, username: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=username, issuer_name=ISSUER)


def qr_data_uri(uri: str) -> str:
    """QR kodu PNG olarak üretir ve data: URI döndürür (CSP img-src data: izinli)."""
    image = qrcode.make(uri)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def verify_code(secret: str | None, code: str | None) -> bool:
    if not secret or not code:
        return False
    code = code.strip().replace(" ", "")
    if not code.isdigit() or len(code) != 6:
        return False
    # valid_window=1: saat kaymasına karşı ±30 sn tolerans
    return pyotp.TOTP(secret).verify(code, valid_window=1)
