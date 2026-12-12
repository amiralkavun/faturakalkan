"""Uygulama ayarları ve tüm sabit eşikler (magic number yok)."""
from __future__ import annotations

import os
import secrets
from datetime import timedelta
from pathlib import Path

from cryptography.fernet import Fernet

BASE_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = BASE_DIR / "instance"
MODELS_DIR = BASE_DIR / "models"
REPORTS_DIR = BASE_DIR / "reports"
MODEL_PATH = MODELS_DIR / "fraud_model.joblib"

# --- Parola politikası (G1) ---
PASSWORD_MIN_LENGTH = 10
COMMON_PASSWORDS_FILE = BASE_DIR / "app" / "security" / "common_passwords.txt"

# --- Giriş saldırısı tespiti (G2, G3) ---
BRUTE_FORCE_WINDOW = timedelta(minutes=10)
BRUTE_FORCE_MAX_FAILURES = 5
ACCOUNT_LOCK_DURATION = timedelta(minutes=15)
SPRAYING_WINDOW = timedelta(minutes=10)
SPRAYING_MAX_DISTINCT_USERS = 5
IP_BLOCK_DURATION = timedelta(minutes=30)
LOGIN_MIN_RESPONSE_SECONDS = 0.35  # sabit süreli cevap (kullanıcı adı sızıntısını önler)

# --- Oturum (G5) ---
SESSION_IDLE_TIMEOUT = timedelta(minutes=30)

# --- Dosya yükleme (G10) ---
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
ALLOWED_UPLOAD_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}

# --- Kural motoru eşikleri (Bölüm 6.3) ---
NIGHT_START_HOUR = 0
NIGHT_END_HOUR = 6
R1_AMOUNT_RATIO = 5.0
R2_MIN_TX_1H = 5
R2_SUM_RATIO = 4.0
R3_MIN_SMALL_ONLINE_10M = 4
R3_SMALL_AMOUNT = 20.0
R4_WINDOW_MINUTES = 10
R5_INVOICE_RATIO = 2.5
USER_HISTORY_DAYS = 90
PROVIDER_HISTORY_COUNT = 6
TRANSFER_NEW_PAYEE_RATIO = 8.0  # R7: yeni alıcıya normalin çok üstünde transfer
TRANSFER_NEW_PAYEE_MIN_AMOUNT = 5000.0  # R7: küçük havaleler için alarm üretme
R6_MIN_SAME_TYPE_HISTORY = 2  # R6: aynı türde en az bu kadar geçmiş fatura varken yeni sağlayıcı şüphelidir

# --- Uyarı ciddiyeti ---
HIGH_RISK_SCORE = 0.8

INVOICE_TYPES = {
    "electricity": "Elektrik",
    "water": "Su",
    "natural_gas": "Doğalgaz",
    "internet": "İnternet",
    "phone": "Telefon",
    "rent": "Kira",
    "other": "Diğer",
}
CHANNELS = {"card": "Kart", "transfer": "Havale/EFT", "cash": "Nakit", "online": "Online"}


def _read_or_create(path: Path, factory) -> str:
    """Anahtar dosyası yoksa üretir; varsa okur. Anahtarlar repoya girmez (instance/)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    value = factory()
    path.write_text(value, encoding="utf-8")
    return value


class Config:
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_TIME_LIMIT = None  # token oturum boyunca geçerli
    MAX_CONTENT_LENGTH = MAX_UPLOAD_BYTES + 512 * 1024  # form alanları için pay
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE") == "1"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = SESSION_IDLE_TIMEOUT
    DEBUG = False
    TESTING = False

    def __init__(self, instance_dir: Path | None = None) -> None:
        self.INSTANCE_DIR = Path(instance_dir or INSTANCE_DIR)
        self.UPLOAD_DIR = self.INSTANCE_DIR / "uploads"
        self.SQLALCHEMY_DATABASE_URI = "sqlite:///" + (self.INSTANCE_DIR / "faturakalkan.db").as_posix()
        self.SECRET_KEY = os.environ.get("FLASK_SECRET_KEY") or _read_or_create(
            self.INSTANCE_DIR / "secret_key", lambda: secrets.token_hex(32)
        )
        self.FERNET_KEY = os.environ.get("FATURAKALKAN_FERNET_KEY") or _read_or_create(
            self.INSTANCE_DIR / "fernet.key", lambda: Fernet.generate_key().decode()
        )
