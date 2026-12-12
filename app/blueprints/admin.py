"""Yönetim paneli: kullanıcılar, güvenlik izleme, denetim kaydı, model. Sadece admin (G9, G14)."""
from __future__ import annotations

import json
from datetime import timedelta

from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user
from sqlalchemy import func

from ..config import REPORTS_DIR
from ..detection import login_monitor
from ..extensions import db
from ..forms import ConfirmForm
from ..models import Alert, AuditLog, BlockedIP, LoginAttempt, User, now
from ..security.audit import log_event, verify_chain
from ..security.decorators import admin_required

bp = Blueprint("admin", __name__, url_prefix="/admin")

ROLES = ("user", "admin")
LOGIN_ATTACK_TYPES = ("brute_force", "password_spraying", "account_locked", "new_login_location")
AUDIT_PAGE_SIZE = 50
ALLOWED_FIGURES = {"roc_curves.png", "pr_curves.png", "feature_importance.png", "threshold_vs_f1.png",
                   "confusion_matrix_hybrid.png", "data_distribution.png"}


def _require_csrf() -> None:
    if not ConfirmForm().validate_on_submit():
        abort(400)


def _get_user_or_404(user_id: int) -> User:
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    return user


# ---------------------------------------------------------------- Kullanıcılar

@bp.route("/users")
@admin_required
def users():
    all_users = User.query.order_by(User.id).all()
    return render_template("admin/users.html", users=all_users, roles=ROLES)


@bp.route("/users/<int:user_id>/role", methods=["POST"])
@admin_required
def change_role(user_id: int):
    _require_csrf()
    user = _get_user_or_404(user_id)
    new_role = request.form.get("role", "")
    if new_role not in ROLES:
        abort(400)
    if user.id == current_user.id:
        # Kendi rolünü değiştirmek yasak: son adminin kendini düşürmesini de engeller (G14)
        flash("Kendi rolünüzü değiştiremezsiniz.", "error")
        return redirect(url_for("admin.users"))
    old_role = user.role
    user.role = new_role
    log_event("role_changed", user_id=current_user.id,
              details={"target_user_id": user.id, "old_role": old_role, "new_role": new_role}, commit=False)
    db.session.commit()
    flash(f"{user.username} kullanıcısının rolü '{new_role}' yapıldı.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:user_id>/lock", methods=["POST"])
@admin_required
def lock_user(user_id: int):
    _require_csrf()
    user = _get_user_or_404(user_id)
    if user.id == current_user.id:
        flash("Kendi hesabınızı kilitleyemezsiniz.", "error")
        return redirect(url_for("admin.users"))
    user.is_active = False
    log_event("user_disabled", user_id=current_user.id, details={"target_user_id": user.id}, commit=False)
    db.session.commit()
    flash(f"{user.username} hesabı kilitlendi (devre dışı).", "warning")
    return redirect(request.referrer if request.referrer and "/admin/" in request.referrer else url_for("admin.users"))


@bp.route("/users/<int:user_id>/unlock", methods=["POST"])
@admin_required
def unlock_user(user_id: int):
    _require_csrf()
    user = _get_user_or_404(user_id)
    user.is_active = True
    login_monitor.unlock_user(user)
    log_event("user_unlocked", user_id=current_user.id, details={"target_user_id": user.id}, commit=False)
    db.session.commit()
    flash(f"{user.username} hesabının kilidi açıldı.", "success")
    return redirect(request.referrer if request.referrer and "/admin/" in request.referrer else url_for("admin.users"))


# ---------------------------------------------------------------- Güvenlik izleme

@bp.route("/security")
@admin_required
def security():
    since = now() - timedelta(hours=24)
    attempts = (LoginAttempt.query.filter(LoginAttempt.created_at >= since)
                .order_by(LoginAttempt.created_at.desc()).limit(200).all())
    stats = {
        "total": LoginAttempt.query.filter(LoginAttempt.created_at >= since).count(),
        "failed": LoginAttempt.query.filter(LoginAttempt.created_at >= since,
                                            LoginAttempt.success.is_(False)).count(),
    }
    blocked = BlockedIP.query.filter(BlockedIP.blocked_until > now()).order_by(BlockedIP.blocked_until.desc()).all()
    locked = User.query.filter((User.locked_until > now()) | (User.is_active.is_(False))).all()
    attack_alerts = (Alert.query.filter(Alert.alert_type.in_(LOGIN_ATTACK_TYPES))
                     .order_by(Alert.created_at.desc()).limit(30).all())
    usernames = dict(db.session.query(User.id, User.username).all())
    return render_template("admin/security.html", attempts=attempts, stats=stats, blocked=blocked,
                           locked=locked, attack_alerts=attack_alerts, usernames=usernames)


@bp.route("/blocked-ips/<path:ip>/unblock", methods=["POST"])
@admin_required
def unblock_ip(ip: str):
    _require_csrf()
    if login_monitor.unblock_ip(ip):
        log_event("ip_unblocked", user_id=current_user.id, details={"ip": ip}, commit=False)
        db.session.commit()
        flash(f"{ip} adresinin engeli kaldırıldı.", "success")
    return redirect(url_for("admin.security"))


# ---------------------------------------------------------------- Denetim kaydı

@bp.route("/audit")
@admin_required
def audit():
    action = request.args.get("action", "").strip()
    user_filter = request.args.get("user_id", type=int)
    page = max(request.args.get("page", 1, type=int), 1)
    query = AuditLog.query
    if action:
        query = query.filter(AuditLog.action == action)
    if user_filter:
        query = query.filter(AuditLog.user_id == user_filter)
    total = query.count()
    entries = (query.order_by(AuditLog.id.desc())
               .offset((page - 1) * AUDIT_PAGE_SIZE).limit(AUDIT_PAGE_SIZE).all())
    actions = [row[0] for row in db.session.query(AuditLog.action).distinct().order_by(AuditLog.action)]
    usernames = dict(db.session.query(User.id, User.username).all())
    pages = max((total + AUDIT_PAGE_SIZE - 1) // AUDIT_PAGE_SIZE, 1)
    return render_template("admin/audit.html", entries=entries, actions=actions, action=action,
                           user_filter=user_filter, usernames=usernames, page=page, pages=pages,
                           total=total, chain=None)


@bp.route("/audit/verify", methods=["POST"])
@admin_required
def audit_verify():
    _require_csrf()
    result = verify_chain()
    log_event("audit_verified", user_id=current_user.id,
              details={"ok": result.ok, "checked": result.checked, "first_broken_id": result.first_broken_id})
    flash(result.message, "success" if result.ok else "error")
    return redirect(url_for("admin.audit", broken=result.first_broken_id or ""))


# ---------------------------------------------------------------- Model

def _load_metrics() -> dict | None:
    path = REPORTS_DIR / "metrics.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


@bp.route("/model")
@admin_required
def model():
    from ..detection.model import get_model_info
    status_counts = dict(db.session.query(Alert.status, func.count(Alert.id))
                         .filter(Alert.alert_type.in_(("suspicious_transaction", "abnormal_invoice",
                                                       "duplicate_charge")))
                         .group_by(Alert.status).all())
    reviewed = status_counts.get("confirmed_fraud", 0) + status_counts.get("false_positive", 0)
    live = {
        "total": sum(status_counts.values()),
        "open": status_counts.get("open", 0),
        "confirmed": status_counts.get("confirmed_fraud", 0),
        "false_positive": status_counts.get("false_positive", 0),
        "precision": (status_counts.get("confirmed_fraud", 0) / reviewed) if reviewed else None,
    }
    figures = sorted(name for name in ALLOWED_FIGURES if (REPORTS_DIR / "figures" / name).exists())
    return render_template("admin/model.html", info=get_model_info(), metrics=_load_metrics(),
                           live=live, figures=figures)


@bp.route("/model/figures/<name>")
@admin_required
def model_figure(name: str):
    # Sadece izin verilen dosya adları: path traversal mümkün değil
    if name not in ALLOWED_FIGURES:
        abort(404)
    path = REPORTS_DIR / "figures" / name
    if not path.exists():
        abort(404)
    return send_file(path, mimetype="image/png")
