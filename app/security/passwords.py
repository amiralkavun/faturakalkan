"""Parola hashleme (Argon2id) ve parola politikası (G1)."""
from __future__ import annotations

import re
from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from ..config import COMMON_PASSWORDS_FILE, PASSWORD_MIN_LENGTH

# argon2-cffi varsayılanı Argon2id'dir (OWASP önerisi: m=64 MiB, t=3, p=4 civarı).
_hasher = PasswordHasher()

# Kullanıcı bulunamadığında da hash doğrulaması yapmak için sahte hash.
# Böylece "kullanıcı yok" ile "parola yanlış" cevapları aynı sürede döner (G2).
_DUMMY_HASH = _hasher.hash("FaturaKalkan-dummy-password-0")

PASSWORD_RULES_TEXT = (
    f"En az {PASSWORD_MIN_LENGTH} karakter; büyük harf, küçük harf ve rakam içermeli; "
    "çok yaygın kullanılan parolalardan biri olmamalı."
)


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    """Parolayı doğrular. Hash yoksa sahte hash ile aynı süreyi harcar."""
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


@lru_cache(maxsize=1)
def _common_passwords() -> frozenset[str]:
    lines = COMMON_PASSWORDS_FILE.read_text(encoding="utf-8").splitlines()
    return frozenset(line.strip().lower() for line in lines if line.strip())


def is_common_password(password: str) -> bool:
    """Parola (veya sonundaki rakam/sembol atılmış kökü) yaygın listede mi?

    Ör. 'Password2026!' → kök 'password' listede olduğu için reddedilir.
    """
    lowered = password.lower()
    stem = re.sub(r"[\d\W_]+$", "", lowered)
    common = _common_passwords()
    return lowered in common or (len(stem) >= 4 and stem in common)


def validate_password(password: str, username: str | None = None) -> list[str]:
    """Politikaya uymayan her kural için Türkçe hata mesajı döndürür."""
    errors: list[str] = []
    if len(password) < PASSWORD_MIN_LENGTH:
        errors.append(f"Parola en az {PASSWORD_MIN_LENGTH} karakter olmalı.")
    if not re.search(r"[A-ZÇĞİÖŞÜ]", password):
        errors.append("Parola en az bir büyük harf içermeli.")
    if not re.search(r"[a-zçğıöşü]", password):
        errors.append("Parola en az bir küçük harf içermeli.")
    if not re.search(r"\d", password):
        errors.append("Parola en az bir rakam içermeli.")
    if is_common_password(password):
        errors.append("Bu parola çok yaygın kullanılıyor, başka bir parola seçin.")
    if username and username.lower() in password.lower():
        errors.append("Parola kullanıcı adınızı içermemeli.")
    return errors
