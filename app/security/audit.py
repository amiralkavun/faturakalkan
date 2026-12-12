"""Hash zincirli, değiştirilemez denetim kaydı (G13).

Her kayıt: record_hash = SHA-256(prev_hash + kaydın içeriği)
Bir kayıt elle değiştirilir veya silinirse zincir o noktadan itibaren bozulur.
"""
from __future__ import annotations

import hashlib
import json
import threading
from dataclasses import dataclass

from flask import has_request_context, request

from ..extensions import db
from ..models import AuditLog, now

GENESIS_HASH = "0" * 64
_chain_lock = threading.Lock()  # aynı anda iki kayıt aynı prev_hash'i almasın

# Loglara asla yazılmayacak anahtarlar (G11)
_FORBIDDEN_KEYS = {"password", "parola", "token", "csrf_token", "totp", "code", "subscriber_no", "secret"}


def client_ip() -> str | None:
    return request.remote_addr if has_request_context() else None


def _clean_details(details: dict | None) -> dict:
    return {k: v for k, v in (details or {}).items() if k.lower() not in _FORBIDDEN_KEYS}


def compute_hash(prev_hash: str, user_id, action: str, ip, details: str, created_at) -> str:
    payload = json.dumps(
        {
            "user_id": user_id,
            "action": action,
            "ip": ip,
            "details": details,
            "created_at": created_at.isoformat(timespec="microseconds"),
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256((prev_hash + payload).encode("utf-8")).hexdigest()


def log_event(action: str, user_id: int | None = None, details: dict | None = None,
              ip: str | None = None, commit: bool = True) -> AuditLog:
    """Denetim kaydına yeni bir olay ekler ve zinciri uzatır."""
    with _chain_lock:
        last = db.session.query(AuditLog).order_by(AuditLog.id.desc()).first()
        prev_hash = last.record_hash if last else GENESIS_HASH
        entry = AuditLog(
            user_id=user_id,
            action=action,
            ip_address=ip if ip is not None else client_ip(),
            details=json.dumps(_clean_details(details), ensure_ascii=False, sort_keys=True, default=str),
            created_at=now(),
            prev_hash=prev_hash,
        )
        entry.record_hash = compute_hash(prev_hash, entry.user_id, entry.action, entry.ip_address,
                                         entry.details, entry.created_at)
        db.session.add(entry)
        if commit:
            db.session.commit()
        else:
            db.session.flush()
    return entry


@dataclass
class ChainResult:
    ok: bool
    checked: int
    first_broken_id: int | None = None
    message: str = ""


def verify_chain() -> ChainResult:
    """Zinciri baştan sona yeniden hesaplar; ilk bozuk kaydı bulur."""
    prev_hash = GENESIS_HASH
    checked = 0
    for entry in db.session.query(AuditLog).order_by(AuditLog.id).yield_per(500):
        checked += 1
        if entry.prev_hash != prev_hash:
            return ChainResult(False, checked, entry.id,
                               f"#{entry.id} numaralı kaydın önceki-hash bağlantısı kopuk (araya kayıt silinmiş veya eklenmiş).")
        expected = compute_hash(entry.prev_hash, entry.user_id, entry.action, entry.ip_address,
                                entry.details, entry.created_at)
        if expected != entry.record_hash:
            return ChainResult(False, checked, entry.id,
                               f"#{entry.id} numaralı kaydın içeriği değiştirilmiş.")
        prev_hash = entry.record_hash
    return ChainResult(True, checked, None, f"{checked} kayıt doğrulandı, zincir sağlam.")
