"""Giriş saldırısı tespiti: brute-force (G2) ve password spraying (G3).

Her giriş denemesi LoginAttempt tablosuna yazılır. Her başarısız denemeden sonra:
  * G2: Aynı hesaba 10 dakikada 5 başarısız deneme → hesap 15 dk kilitlenir + brute_force uyarısı
  * G3: Aynı IP'den 10 dakikada 5 farklı kullanıcı adına başarısız deneme → IP 30 dk engellenir
        + password_spraying uyarısı
"""
from __future__ import annotations

import json

from sqlalchemy import func

from .. import config
from ..extensions import db
from ..models import Alert, BlockedIP, LoginAttempt, User, now
from ..security.audit import log_event

# Kilit/engel sırasında gelen denemeler sayaçları tekrar tetiklemesin
_NON_COUNTING_REASONS = ("account_locked", "ip_blocked")


def record_attempt(username: str, user: User | None, ip: str, user_agent: str | None,
                   success: bool, reason: str | None = None) -> LoginAttempt:
    attempt = LoginAttempt(
        username_tried=(username or "")[:255],
        user_id=user.id if user else None,
        ip_address=ip,
        user_agent=(user_agent or "")[:255],
        success=success,
        failure_reason=reason,
    )
    db.session.add(attempt)
    db.session.flush()
    return attempt


def is_ip_blocked(ip: str) -> bool:
    block = db.session.get(BlockedIP, ip)
    return block is not None and block.blocked_until > now()


def _failed_attempts_since(window_start):
    return LoginAttempt.query.filter(
        LoginAttempt.success.is_(False),
        LoginAttempt.created_at >= window_start,
        LoginAttempt.failure_reason.notin_(_NON_COUNTING_REASONS),
    )


def check_brute_force(user: User, ip: str) -> bool:
    """G2. Hesap kilitlendiyse True döner."""
    window_start = now() - config.BRUTE_FORCE_WINDOW
    recent = _failed_attempts_since(window_start).filter(LoginAttempt.user_id == user.id).count()
    # Sayaç başarılı giriş veya admin kilit açması ile sıfırlanır; pencere dışına düşen denemeler sayılmaz.
    user.failed_login_count = min(user.failed_login_count + 1, recent)
    if user.failed_login_count < config.BRUTE_FORCE_MAX_FAILURES or user.is_locked:
        return False

    user.locked_until = now() + config.ACCOUNT_LOCK_DURATION
    distinct_ips = (
        db.session.query(func.count(func.distinct(LoginAttempt.ip_address)))
        .filter(LoginAttempt.user_id == user.id, LoginAttempt.success.is_(False),
                LoginAttempt.created_at >= window_start)
        .scalar()
    )
    minutes = int(config.BRUTE_FORCE_WINDOW.total_seconds() // 60)
    reasons = {
        "rules": [
            f"Son {minutes} dakikada {user.failed_login_count} başarısız giriş denemesi "
            f"(eşik: {config.BRUTE_FORCE_MAX_FAILURES}).",
            f"Denemeler {distinct_ips} farklı IP adresinden geldi."
            + (" Dağıtık saldırı olabilir." if distinct_ips > 1 else ""),
            f"Hesap {int(config.ACCOUNT_LOCK_DURATION.total_seconds() // 60)} dakika kilitlendi.",
        ],
        "last_ip": ip,
    }
    db.session.add(Alert(user_id=user.id, alert_type="brute_force", severity="high",
                         title=f"'{user.username}' hesabına kaba kuvvet (brute-force) saldırısı",
                         reasons=json.dumps(reasons, ensure_ascii=False)))
    log_event("user_locked", user_id=user.id,
              details={"reason": "brute_force", "failures": user.failed_login_count, "distinct_ips": distinct_ips},
              ip=ip, commit=False)
    return True


def check_password_spraying(ip: str) -> bool:
    """G3. IP engellendiyse True döner."""
    if is_ip_blocked(ip):
        return False
    window_start = now() - config.SPRAYING_WINDOW
    usernames = {
        row[0].lower()
        for row in _failed_attempts_since(window_start)
        .filter(LoginAttempt.ip_address == ip)
        .with_entities(LoginAttempt.username_tried)
        .all()
    }
    if len(usernames) < config.SPRAYING_MAX_DISTINCT_USERS:
        return False

    until = now() + config.IP_BLOCK_DURATION
    block = db.session.get(BlockedIP, ip)
    reason = f"Password spraying: {len(usernames)} farklı kullanıcı adı"
    if block:
        block.blocked_until, block.reason, block.created_at = until, reason, now()
    else:
        db.session.add(BlockedIP(ip_address=ip, blocked_until=until, reason=reason))
    minutes = int(config.SPRAYING_WINDOW.total_seconds() // 60)
    reasons = {
        "rules": [
            f"{ip} adresinden son {minutes} dakikada {len(usernames)} farklı kullanıcı adı denendi "
            f"(eşik: {config.SPRAYING_MAX_DISTINCT_USERS}).",
            f"IP adresi {int(config.IP_BLOCK_DURATION.total_seconds() // 60)} dakika engellendi.",
        ],
        "ip": ip,
        "usernames_sample": sorted(usernames)[:10],
    }
    db.session.add(Alert(user_id=None, alert_type="password_spraying", severity="high",
                         title=f"{ip} adresinden parola püskürtme (password spraying) saldırısı",
                         reasons=json.dumps(reasons, ensure_ascii=False)))
    log_event("ip_blocked", details={"reason": "password_spraying", "distinct_users": len(usernames)},
              ip=ip, commit=False)
    return True


def handle_failure(username: str, user: User | None, ip: str, user_agent: str | None, reason: str) -> None:
    """Başarısız denemeyi kaydeder, G2 ve G3 kurallarını değerlendirir."""
    record_attempt(username, user, ip, user_agent, success=False, reason=reason)
    if reason not in _NON_COUNTING_REASONS:
        if user is not None:
            check_brute_force(user, ip)
        check_password_spraying(ip)
    log_event("login_failed", user_id=user.id if user else None,
              details={"username": username[:64], "reason": reason}, ip=ip, commit=False)
    db.session.commit()


def handle_success(user: User, ip: str, user_agent: str | None) -> None:
    """Başarılı girişi kaydeder; daha önce görülmemiş IP ise bilgi uyarısı üretir (G4)."""
    seen_before = LoginAttempt.query.filter_by(user_id=user.id, ip_address=ip, success=True).first()
    has_history = LoginAttempt.query.filter_by(user_id=user.id, success=True).first() is not None
    record_attempt(user.username, user, ip, user_agent, success=True)
    if has_history and not seen_before:
        reasons = {"rules": [f"Hesabınıza daha önce görülmemiş bir IP adresinden ({ip}) giriş yapıldı.",
                             "Bu giriş size ait değilse parolanızı değiştirin ve 2FA'yı açın."],
                   "ip": ip, "user_agent": (user_agent or "")[:120]}
        db.session.add(Alert(user_id=user.id, alert_type="new_login_location", severity="low",
                             title="Yeni bir konumdan giriş", reasons=json.dumps(reasons, ensure_ascii=False)))
    user.failed_login_count = 0
    user.last_login_at = now()
    user.last_login_ip = ip
    log_event("login_success", user_id=user.id, ip=ip, commit=False)
    db.session.commit()


def unlock_user(user: User) -> None:
    user.locked_until = None
    user.failed_login_count = 0


def unblock_ip(ip: str) -> bool:
    block = db.session.get(BlockedIP, ip)
    if block is None:
        return False
    db.session.delete(block)
    return True
