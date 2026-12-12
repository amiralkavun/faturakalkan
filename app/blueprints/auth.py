"""Kimlik doğrulama: kayıt, giriş, 2FA, çıkış, güvenlik ayarları."""
from __future__ import annotations

import time

from flask import (Blueprint, abort, current_app, flash, redirect, render_template, request, session,
                   url_for)
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func

from ..detection import login_monitor
from ..extensions import db
from ..forms import (ChangePasswordForm, ConfirmForm, DisableTotpForm, EnableTotpForm, LoginForm,
                     RegisterForm, TotpForm)
from ..models import LoginAttempt, User
from ..security import totp
from ..security.audit import log_event
from ..security.crypto import decrypt_str, encrypt_str
from ..security.passwords import hash_password, needs_rehash, verify_password

bp = Blueprint("auth", __name__)

GENERIC_LOGIN_ERROR = "Kullanıcı adı veya parola hatalı."
PENDING_2FA_MAX_AGE = 300  # saniye


def _client() -> tuple[str, str]:
    return request.remote_addr or "0.0.0.0", request.headers.get("User-Agent", "")[:255]


def _equalize_response_time(started: float) -> None:
    """Cevap süresini sabitler: kullanıcı adının var olup olmadığı süreden anlaşılmasın (G2)."""
    minimum = current_app.config.get("LOGIN_MIN_RESPONSE_SECONDS")
    if minimum is None:
        from ..config import LOGIN_MIN_RESPONSE_SECONDS as minimum
    remaining = minimum - (time.perf_counter() - started)
    if remaining > 0:
        time.sleep(remaining)


def _find_user(username: str) -> User | None:
    return User.query.filter(func.lower(User.username) == username.strip().lower()).first()


def _finish_login(user: User, ip: str, user_agent: str) -> None:
    # Session fixation koruması: giriş öncesi oturumdaki her şey atılır, yeni oturum başlar (G5)
    session.clear()
    login_user(user, remember=False)
    session.permanent = True
    session["last_seen"] = time.time()
    login_monitor.handle_success(user, ip, user_agent)


def _check_credentials(username: str, password: str, ip: str, user_agent: str) -> User | None:
    """Parolayı doğrular. Başarısızlıkta nedeni loglar ama dışarıya hep aynı cevabı verir."""
    user = _find_user(username)
    password_ok = verify_password(user.password_hash if user else None, password)
    if user is None:
        reason = "unknown_user"
    elif not user.is_active:
        reason = "inactive"
    elif user.is_locked:
        reason = "account_locked"
    elif not password_ok:
        reason = "bad_password"
    else:
        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)
        return user
    login_monitor.handle_failure(username, user, ip, user_agent, reason)
    return None


def _block_if_ip_blocked(username: str = "") -> None:
    ip, user_agent = _client()
    if login_monitor.is_ip_blocked(ip):
        login_monitor.handle_failure(username or "-", None, ip, user_agent, "ip_blocked")
        abort(429)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    form = LoginForm()
    if request.method == "POST":
        _block_if_ip_blocked(form.username.data or "")
    if form.validate_on_submit():
        started = time.perf_counter()
        ip, user_agent = _client()
        user = _check_credentials(form.username.data, form.password.data, ip, user_agent)
        _equalize_response_time(started)
        if user is None:
            flash(GENERIC_LOGIN_ERROR, "error")
        elif user.totp_enabled:
            session.clear()
            session["pending_2fa"] = {"user_id": user.id, "at": time.time()}
            db.session.commit()
            return redirect(url_for("auth.login_2fa"))
        else:
            _finish_login(user, ip, user_agent)
            flash(f"Hoş geldiniz, {user.username}!", "success")
            return redirect(url_for("dashboard.index"))
    return render_template("auth/login.html", form=form)


@bp.route("/login/2fa", methods=["GET", "POST"])
def login_2fa():
    pending = session.get("pending_2fa")
    if not pending or time.time() - pending.get("at", 0) > PENDING_2FA_MAX_AGE:
        session.pop("pending_2fa", None)
        flash("Lütfen tekrar giriş yapın.", "warning")
        return redirect(url_for("auth.login"))
    user = db.session.get(User, pending["user_id"])
    if user is None:
        session.clear()
        return redirect(url_for("auth.login"))
    form = TotpForm()
    if request.method == "POST":
        _block_if_ip_blocked(user.username)
    if form.validate_on_submit():
        started = time.perf_counter()
        ip, user_agent = _client()
        secret = decrypt_str(user.totp_secret_encrypted)
        if user.is_locked or not user.is_active:
            login_monitor.handle_failure(user.username, user, ip, user_agent, "account_locked")
            ok = False
        elif totp.verify_code(secret, form.code.data):
            ok = True
        else:
            login_monitor.handle_failure(user.username, user, ip, user_agent, "bad_totp")
            ok = False
        _equalize_response_time(started)
        if ok:
            _finish_login(user, ip, user_agent)
            flash(f"Hoş geldiniz, {user.username}!", "success")
            return redirect(url_for("dashboard.index"))
        if user.is_locked:
            session.clear()
            flash(GENERIC_LOGIN_ERROR, "error")
            return redirect(url_for("auth.login"))
        flash("Doğrulama kodu hatalı.", "error")
    return render_template("auth/login_2fa.html", form=form)


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    form = RegisterForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        email = form.email.data.strip().lower()
        taken = User.query.filter(
            (func.lower(User.username) == username.lower()) | (func.lower(User.email) == email)
        ).first()
        if taken:
            flash("Bu kullanıcı adı veya e-posta kullanılamıyor.", "error")
        else:
            user = User(username=username, email=email, password_hash=hash_password(form.password.data))
            db.session.add(user)
            db.session.flush()
            log_event("user_registered", user_id=user.id, details={"username": username})
            flash("Kayıt başarılı. Şimdi giriş yapabilirsiniz.", "success")
            return redirect(url_for("auth.login"))
    return render_template("auth/register.html", form=form)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    form = ConfirmForm()
    if not form.validate_on_submit():
        abort(400)
    log_event("logout", user_id=current_user.id)
    logout_user()
    session.clear()
    flash("Çıkış yaptınız.", "info")
    return redirect(url_for("auth.login"))


# ---------------------------------------------------------------- Güvenlik ayarları

def _settings_context(**forms):
    recent_logins = (LoginAttempt.query.filter_by(user_id=current_user.id, success=True)
                     .order_by(LoginAttempt.created_at.desc()).limit(10).all())
    context = {
        "password_form": ChangePasswordForm(current_user.username),
        "enable_form": EnableTotpForm(),
        "disable_form": DisableTotpForm(),
        "setup_form": ConfirmForm(),
        "recent_logins": recent_logins,
        "qr": None,
        "secret": None,
    }
    secret = decrypt_str(current_user.totp_secret_encrypted)
    if secret and not current_user.totp_enabled:
        context["qr"] = totp.qr_data_uri(totp.provisioning_uri(secret, current_user.username))
        context["secret"] = secret
    context.update(forms)
    return context


@bp.route("/security")
@login_required
def security_settings():
    return render_template("auth/security.html", **_settings_context())


@bp.route("/security/2fa/setup", methods=["POST"])
@login_required
def totp_setup():
    if not ConfirmForm().validate_on_submit():
        abort(400)
    if current_user.totp_enabled:
        flash("2FA zaten etkin.", "info")
    else:
        # Secret şifreli olarak saklanır; kod doğrulanana kadar 2FA etkin sayılmaz (G11)
        current_user.totp_secret_encrypted = encrypt_str(totp.new_secret())
        db.session.commit()
        flash("Kimlik doğrulayıcı uygulamanızla QR kodu okutun ve üretilen kodu girin.", "info")
    return redirect(url_for("auth.security_settings"))


@bp.route("/security/2fa/enable", methods=["POST"])
@login_required
def totp_enable():
    form = EnableTotpForm()
    secret = decrypt_str(current_user.totp_secret_encrypted)
    if form.validate_on_submit() and secret and totp.verify_code(secret, form.code.data):
        current_user.totp_enabled = True
        log_event("2fa_enabled", user_id=current_user.id, commit=False)
        db.session.commit()
        flash("İki faktörlü doğrulama etkinleştirildi.", "success")
        return redirect(url_for("auth.security_settings"))
    flash("Kod doğrulanamadı. Lütfen tekrar deneyin.", "error")
    return render_template("auth/security.html", **_settings_context(enable_form=form)), 400


@bp.route("/security/2fa/disable", methods=["POST"])
@login_required
def totp_disable():
    form = DisableTotpForm()
    secret = decrypt_str(current_user.totp_secret_encrypted)
    if (form.validate_on_submit() and verify_password(current_user.password_hash, form.password.data)
            and totp.verify_code(secret, form.code.data)):
        current_user.totp_enabled = False
        current_user.totp_secret_encrypted = None
        log_event("2fa_disabled", user_id=current_user.id, commit=False)
        db.session.commit()
        flash("İki faktörlü doğrulama kapatıldı.", "warning")
        return redirect(url_for("auth.security_settings"))
    flash("Parola veya kod hatalı.", "error")
    return render_template("auth/security.html", **_settings_context(disable_form=form)), 400


@bp.route("/security/password", methods=["POST"])
@login_required
def change_password():
    form = ChangePasswordForm(current_user.username)
    if form.validate_on_submit():
        if not verify_password(current_user.password_hash, form.current_password.data):
            form.current_password.errors.append("Mevcut parola hatalı.")
        else:
            current_user.password_hash = hash_password(form.new_password.data)
            log_event("password_changed", user_id=current_user.id, commit=False)
            db.session.commit()
            flash("Parolanız değiştirildi.", "success")
            return redirect(url_for("auth.security_settings"))
    return render_template("auth/security.html", **_settings_context(password_form=form)), 400
