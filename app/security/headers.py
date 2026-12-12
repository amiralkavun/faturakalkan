"""Her istekte çalışan güvenlik katmanı: güvenlik başlıkları, CSP (G8, G12)
ve hareketsizlik zaman aşımı (G5)."""
from __future__ import annotations

from datetime import datetime

from flask import Flask, flash, redirect, request, session, url_for
from flask_login import current_user, logout_user

from ..config import SESSION_IDLE_TIMEOUT

CONTENT_SECURITY_POLICY = "; ".join([
    "default-src 'self'",
    "script-src 'self'",          # satır içi script yok
    "style-src 'self'",           # satır içi stil yok
    "img-src 'self' data:",       # 2FA QR kodu data: URI
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])

SECURITY_HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


def register_security_hooks(app: Flask) -> None:
    @app.before_request
    def enforce_idle_timeout():
        if request.endpoint == "static" or not current_user.is_authenticated:
            return None
        now_ts = datetime.now().timestamp()
        last_seen = session.get("last_seen")
        if last_seen is not None and now_ts - last_seen > SESSION_IDLE_TIMEOUT.total_seconds():
            from .audit import log_event
            log_event("session_timeout", user_id=current_user.id)
            logout_user()
            session.clear()
            flash("Oturumunuz 30 dakika hareketsizlik nedeniyle sonlandırıldı. Lütfen tekrar giriş yapın.", "warning")
            return redirect(url_for("auth.login"))
        session["last_seen"] = now_ts
        session.permanent = True
        return None

    @app.after_request
    def set_security_headers(response):
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if request.endpoint != "static":
            # Kişisel finans verisi tarayıcı önbelleğinde kalmasın
            response.headers["Cache-Control"] = "no-store"
        response.headers.pop("Server", None)
        return response
