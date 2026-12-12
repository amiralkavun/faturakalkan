"""Güvenlik ve dolandırıcılık uyarıları + kullanıcı geri bildirimi."""
from __future__ import annotations

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..forms import ConfirmForm
from ..models import Alert, Invoice, Transaction
from ..security.audit import log_event

bp = Blueprint("alerts", __name__, url_prefix="/alerts")

ALERT_TYPE_LABELS = {
    "suspicious_transaction": "Şüpheli işlem",
    "abnormal_invoice": "Anormal fatura",
    "duplicate_charge": "Mükerrer çekim",
    "brute_force": "Kaba kuvvet saldırısı",
    "password_spraying": "Parola püskürtme",
    "new_login_location": "Yeni konumdan giriş",
    "account_locked": "Hesap kilitlendi",
}
STATUS_LABELS = {"open": "Açık", "confirmed_fraud": "Dolandırıcılık (onaylandı)", "false_positive": "Yanlış alarm"}
FEEDBACK_VALUES = ("confirmed_fraud", "false_positive")


def get_own_alert(alert_id: int) -> Alert:
    """IDOR koruması (G9): kullanıcı yalnızca kendi uyarılarını görür."""
    alert = Alert.query.filter_by(id=alert_id, user_id=current_user.id).first()
    if alert is None:
        abort(404)
    return alert


def _related(alert: Alert):
    transaction = invoice = None
    if alert.related_transaction_id:
        transaction = Transaction.query.filter_by(id=alert.related_transaction_id, user_id=current_user.id).first()
    if alert.related_invoice_id:
        invoice = Invoice.query.filter_by(id=alert.related_invoice_id, user_id=current_user.id).first()
    return transaction, invoice


@bp.route("/")
@login_required
def index():
    status = request.args.get("status", "open")
    query = Alert.query.filter_by(user_id=current_user.id)
    if status in STATUS_LABELS:
        query = query.filter(Alert.status == status)
    alerts = query.order_by(Alert.created_at.desc()).limit(300).all()
    counts = {s: Alert.query.filter_by(user_id=current_user.id, status=s).count() for s in STATUS_LABELS}
    return render_template("alerts/index.html", alerts=alerts, status=status, counts=counts,
                           type_labels=ALERT_TYPE_LABELS, status_labels=STATUS_LABELS)


@bp.route("/<int:alert_id>")
@login_required
def detail(alert_id: int):
    alert = get_own_alert(alert_id)
    transaction, invoice = _related(alert)
    return render_template("alerts/detail.html", alert=alert, transaction=transaction, invoice=invoice,
                           type_labels=ALERT_TYPE_LABELS, status_labels=STATUS_LABELS, reasons=alert.reasons_data)


@bp.route("/<int:alert_id>/feedback", methods=["POST"])
@login_required
def feedback(alert_id: int):
    if not ConfirmForm().validate_on_submit():
        abort(400)
    alert = get_own_alert(alert_id)
    value = request.form.get("value")
    if value not in FEEDBACK_VALUES:
        abort(400)
    alert.status = value
    transaction, invoice = _related(alert)
    # "Bu işlemi ben yaptım" → kırmızı işaret kalkar; etiket sonraki eğitimlerde kullanılabilir
    for item in (transaction, invoice):
        if item is not None:
            item.is_flagged = value == "confirmed_fraud"
    log_event("alert_feedback", user_id=current_user.id, details={"alert_id": alert.id, "status": value},
              commit=False)
    db.session.commit()
    flash("Geri bildiriminiz kaydedildi. Teşekkürler!" if value == "false_positive"
          else "İşlem dolandırıcılık olarak işaretlendi. Kartınızı/hesabınızı bankanıza bildirmeyi unutmayın.",
          "success" if value == "false_positive" else "warning")
    return redirect(url_for("alerts.detail", alert_id=alert.id))
