"""FaturaKalkan uygulama fabrikası."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from flask import Flask, render_template

from .config import Config, INVOICE_TYPES, CHANNELS
from .extensions import csrf, db, login_manager

ERROR_MESSAGES = {
    400: "İstek geçersiz veya güvenlik doğrulaması (CSRF) başarısız oldu.",
    403: "Bu sayfaya erişim yetkiniz yok.",
    404: "Aradığınız sayfa bulunamadı.",
    405: "Bu işlem bu yöntemle yapılamaz.",
    413: "Yüklenen dosya çok büyük (en fazla 5 MB).",
    429: "Çok fazla deneme yapıldı. Lütfen daha sonra tekrar deneyin.",
    500: "Beklenmeyen bir hata oluştu.",
}


def format_tl(value) -> str:
    """1234.5 → '1.234,50 ₺'"""
    if value is None:
        return "-"
    amount = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    text = f"{amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{text} ₺"


def create_app(overrides: dict | None = None, instance_dir: str | Path | None = None) -> Flask:
    config = Config(instance_dir)
    app = Flask(__name__, instance_path=str(config.INSTANCE_DIR))
    app.config.from_object(config)
    if overrides:
        app.config.update(overrides)
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from .security.headers import register_security_hooks
    register_security_hooks(app)

    from .blueprints import admin, alerts, auth, dashboard, invoices, reports, transactions
    for module in (auth, dashboard, invoices, transactions, reports, alerts, admin):
        app.register_blueprint(module.bp)

    _register_template_helpers(app)
    _register_error_handlers(app)

    with app.app_context():
        from . import models  # noqa: F401  (tabloların ve user_loader'ın kaydı için)
        db.create_all()
        models.seed_system_categories()

    return app


def _register_template_helpers(app: Flask) -> None:
    from .security.passwords import PASSWORD_RULES_TEXT

    app.jinja_env.filters["tl"] = format_tl
    app.jinja_env.filters["dt"] = lambda d: d.strftime("%d.%m.%Y %H:%M") if d else "-"
    app.jinja_env.filters["d"] = lambda d: d.strftime("%d.%m.%Y") if d else "-"
    app.jinja_env.filters["pct"] = lambda v: f"%{float(v) * 100:.0f}" if v is not None else "-"

    app.jinja_env.globals["has_endpoint"] = lambda name: name in app.view_functions

    @app.context_processor
    def inject_globals():
        return {
            "INVOICE_TYPES": INVOICE_TYPES,
            "CHANNELS": CHANNELS,
            "PASSWORD_RULES_TEXT": PASSWORD_RULES_TEXT,
        }


def _register_error_handlers(app: Flask) -> None:
    def handler(error):
        code = getattr(error, "code", 500) or 500
        if code not in ERROR_MESSAGES:
            code = 500
        return render_template("error.html", code=code, message=ERROR_MESSAGES[code]), code

    for code in ERROR_MESSAGES:
        app.register_error_handler(code, handler)
