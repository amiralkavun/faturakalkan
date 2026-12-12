"""Güvenli dosya yükleme (G10).

Kontroller:
  1. Uzantı beyaz listesi: pdf, png, jpg, jpeg
  2. Dosya imzası (magic bytes) — uzantıyla UYUMLU olmalı (.exe → .pdf yapılmış dosya reddedilir)
  3. Boyut ≤ 5 MB
  4. Orijinal ad diske yazılmaz; rastgele UUID kullanılır (path traversal imkânsız)
  5. Dosya Fernet ile şifrelenip static/ dışında (instance/uploads) saklanır
"""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from flask import current_app
from werkzeug.datastructures import FileStorage

from ..config import ALLOWED_UPLOAD_EXTENSIONS, MAX_UPLOAD_BYTES
from .crypto import decrypt_bytes, encrypt_bytes

# uzantı → (MIME türü, beklenen dosya imzası)
SIGNATURES = {
    "pdf": ("application/pdf", b"%PDF-"),
    "png": ("image/png", b"\x89PNG\r\n\x1a\n"),
    "jpg": ("image/jpeg", b"\xff\xd8\xff"),
    "jpeg": ("image/jpeg", b"\xff\xd8\xff"),
}
STORED_NAME_PATTERN = re.compile(r"^[0-9a-f]{32}\.bin$")


class UploadError(ValueError):
    pass


@dataclass
class StoredFile:
    stored_name: str
    original_name: str
    mime: str


def _upload_dir() -> Path:
    path = Path(current_app.config["UPLOAD_DIR"])
    path.mkdir(parents=True, exist_ok=True)
    return path


def safe_display_name(filename: str) -> str:
    """Kullanıcıya gösterilecek/indirmede kullanılacak adı temizler (diske yazılmaz)."""
    name = filename.replace("\\", "/").split("/")[-1]
    name = re.sub(r"[^\w.\- ()]", "_", name, flags=re.UNICODE).strip(" .")
    return name[:100] or "ek"


def validate_upload(file: FileStorage) -> tuple[bytes, str, str]:
    """Dosyayı doğrular; (içerik, uzantı, mime) döndürür, uygun değilse UploadError."""
    filename = file.filename or ""
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_UPLOAD_EXTENSIONS:
        raise UploadError("Sadece PDF, PNG ve JPG dosyaları yüklenebilir.")
    data = file.stream.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise UploadError("Dosya en fazla 5 MB olabilir.")
    if not data:
        raise UploadError("Dosya boş.")
    mime, signature = SIGNATURES[extension]
    if not data.startswith(signature):
        raise UploadError("Dosya içeriği uzantısıyla uyuşmuyor (dosya imzası geçersiz).")
    return data, extension, mime


def save_encrypted(file: FileStorage) -> StoredFile:
    data, _extension, mime = validate_upload(file)
    stored_name = f"{uuid.uuid4().hex}.bin"
    (_upload_dir() / stored_name).write_bytes(encrypt_bytes(data))
    return StoredFile(stored_name=stored_name, original_name=safe_display_name(file.filename or ""), mime=mime)


def _stored_path(stored_name: str) -> Path:
    if not STORED_NAME_PATTERN.match(stored_name or ""):
        raise UploadError("Geçersiz dosya adı.")
    return _upload_dir() / stored_name


def load_decrypted(stored_name: str) -> bytes:
    return decrypt_bytes(_stored_path(stored_name).read_bytes())


def delete_stored(stored_name: str | None) -> None:
    if stored_name:
        try:
            _stored_path(stored_name).unlink(missing_ok=True)
        except UploadError:
            pass
