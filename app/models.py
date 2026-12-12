"""Tüm veritabanı modelleri."""
from __future__ import annotations

import json
from datetime import datetime

from flask_login import UserMixin

from .extensions import db, login_manager


def now() -> datetime:
    """Uygulama genelinde tek zaman kaynağı (yerel saat, saat dilimsiz)."""
    return datetime.now()


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="user")
    totp_secret_encrypted = db.Column(db.Text, nullable=True)
    totp_enabled = db.Column(db.Boolean, nullable=False, default=False)
    failed_login_count = db.Column(db.Integer, nullable=False, default=0)
    locked_until = db.Column(db.DateTime, nullable=True)
    last_login_at = db.Column(db.DateTime, nullable=True)
    last_login_ip = db.Column(db.String(45), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=now)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_locked(self) -> bool:
        return self.locked_until is not None and self.locked_until > now()


@login_manager.user_loader
def load_user(user_id: str):
    user = db.session.get(User, int(user_id))
    return user if user and user.is_active else None


class LoginAttempt(db.Model):
    __tablename__ = "login_attempts"

    id = db.Column(db.Integer, primary_key=True)
    username_tried = db.Column(db.String(255), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    ip_address = db.Column(db.String(45), nullable=False, index=True)
    user_agent = db.Column(db.String(255), nullable=True)
    success = db.Column(db.Boolean, nullable=False)
    failure_reason = db.Column(db.String(32), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=now, index=True)


class BlockedIP(db.Model):
    __tablename__ = "blocked_ips"

    ip_address = db.Column(db.String(45), primary_key=True)
    blocked_until = db.Column(db.DateTime, nullable=False)
    reason = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=now)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=True, index=True)
    action = db.Column(db.String(64), nullable=False, index=True)
    ip_address = db.Column(db.String(45), nullable=True)
    details = db.Column(db.Text, nullable=False, default="{}")
    created_at = db.Column(db.DateTime, nullable=False, default=now)
    prev_hash = db.Column(db.String(64), nullable=False)
    record_hash = db.Column(db.String(64), nullable=False)


class Alert(db.Model):
    __tablename__ = "alerts"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    alert_type = db.Column(db.String(40), nullable=False)
    severity = db.Column(db.String(10), nullable=False, default="medium")
    title = db.Column(db.String(255), nullable=False)
    reasons = db.Column(db.Text, nullable=False, default="{}")
    related_transaction_id = db.Column(db.Integer, nullable=True)
    related_invoice_id = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="open")
    created_at = db.Column(db.DateTime, nullable=False, default=now, index=True)

    @property
    def reasons_data(self) -> dict:
        try:
            return json.loads(self.reasons or "{}")
        except ValueError:
            return {}


# ---------------------------------------------------------------- Finans modelleri

SYSTEM_CATEGORIES = [
    ("Maaş", "income"), ("Burs", "income"), ("Diğer Gelir", "income"),
    ("Market", "expense"), ("Restoran", "expense"), ("Ulaşım", "expense"), ("Fatura", "expense"),
    ("Kira", "expense"), ("Sağlık", "expense"), ("Eğitim", "expense"), ("Eğlence", "expense"),
    ("Giyim", "expense"), ("Elektronik", "expense"), ("Diğer Gider", "expense"),
]


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)  # null = sistem
    name = db.Column(db.String(64), nullable=False)
    type = db.Column(db.String(10), nullable=False)


def seed_system_categories() -> None:
    existing = {c.name for c in Category.query.filter_by(user_id=None).all()}
    for name, kind in SYSTEM_CATEGORIES:
        if name not in existing:
            db.session.add(Category(user_id=None, name=name, type=kind))
    db.session.commit()


def system_category(name: str) -> Category:
    return Category.query.filter_by(user_id=None, name=name).one()


class Invoice(db.Model):
    __tablename__ = "invoices"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    invoice_type = db.Column(db.String(20), nullable=False)
    provider = db.Column(db.String(128), nullable=False)
    subscriber_no_encrypted = db.Column(db.Text, nullable=True)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    period = db.Column(db.String(7), nullable=False)  # yyyy-MM
    issue_date = db.Column(db.Date, nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(10), nullable=False, default="unpaid")
    paid_at = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    attachment_path = db.Column(db.String(64), nullable=True)
    attachment_original_name = db.Column(db.String(255), nullable=True)
    attachment_mime = db.Column(db.String(64), nullable=True)
    risk_score = db.Column(db.Float, nullable=True)
    is_flagged = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=now)


class Transaction(db.Model):
    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    type = db.Column(db.String(10), nullable=False)  # income / expense
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    occurred_at = db.Column(db.DateTime, nullable=False, index=True)
    description = db.Column(db.String(255), nullable=True)
    merchant = db.Column(db.String(128), nullable=True)
    channel = db.Column(db.String(10), nullable=False, default="card")
    city = db.Column(db.String(64), nullable=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey("invoices.id"), nullable=True)
    risk_score = db.Column(db.Float, nullable=True)
    is_flagged = db.Column(db.Boolean, nullable=False, default=False)
    source = db.Column(db.String(10), nullable=False, default="manual")
    created_at = db.Column(db.DateTime, nullable=False, default=now)

    category = db.relationship("Category")
