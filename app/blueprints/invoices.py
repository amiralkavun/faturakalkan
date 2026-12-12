"""Faturalar: liste, ekleme/düzenleme, ek yükleme/indirme, ödendi işaretleme."""
from __future__ import annotations

import io
from collections import defaultdict
from datetime import date

from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required

from .. import services
from ..config import INVOICE_TYPES
from ..extensions import db
from ..forms import ConfirmForm, InvoiceForm
from ..models import Invoice
from ..security import uploads
from ..security.audit import log_event
from ..security.crypto import decrypt_str, mask

bp = Blueprint("invoices", __name__, url_prefix="/invoices")

STATUS_LABELS = {"unpaid": "Ödenmedi", "paid": "Ödendi", "overdue": "Gecikmiş"}


def get_own_invoice(invoice_id: int) -> Invoice:
    """IDOR koruması (G9): kayıt yalnızca sahibine görünür; başkasınınki için 404."""
    invoice = Invoice.query.filter_by(id=invoice_id, user_id=current_user.id).first()
    if invoice is None:
        abort(404)
    return invoice


def _require_csrf() -> None:
    if not ConfirmForm().validate_on_submit():
        abort(400)


def _monthly_chart(user_id: int) -> dict:
    """Fatura türüne göre son 12 dönemin tutarları (Chart.js için)."""
    today = date.today()
    periods = []
    year, month = today.year, today.month
    for _ in range(12):
        periods.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    periods.reverse()
    totals: dict[str, dict[str, float]] = defaultdict(lambda: dict.fromkeys(periods, 0.0))
    for inv in Invoice.query.filter(Invoice.user_id == user_id, Invoice.period >= periods[0]).all():
        if inv.period in periods:
            totals[inv.invoice_type][inv.period] += float(inv.amount)
    return {
        "labels": periods,
        "datasets": [{"label": INVOICE_TYPES[t], "data": list(v.values())} for t, v in sorted(totals.items())],
    }


@bp.route("/")
@login_required
def index():
    services.refresh_overdue(current_user.id)
    filters = {k: request.args.get(k, "").strip() for k in ("type", "provider", "period", "status")}
    query = Invoice.query.filter_by(user_id=current_user.id)
    if filters["type"] in INVOICE_TYPES:
        query = query.filter(Invoice.invoice_type == filters["type"])
    if filters["provider"]:
        # ORM parametreli sorgu üretir: arama metni SQL'e asla string olarak eklenmez (G7)
        query = query.filter(Invoice.provider.ilike(f"%{filters['provider']}%"))
    if filters["period"]:
        query = query.filter(Invoice.period == filters["period"])
    if filters["status"] in STATUS_LABELS:
        query = query.filter(Invoice.status == filters["status"])
    invoices = query.order_by(Invoice.due_date.desc(), Invoice.id.desc()).all()
    return render_template("invoices/index.html", invoices=invoices, filters=filters,
                           status_labels=STATUS_LABELS, chart=_monthly_chart(current_user.id), action_form=ConfirmForm())


@bp.route("/<int:invoice_id>")
@login_required
def detail(invoice_id: int):
    invoice = get_own_invoice(invoice_id)
    return render_template("invoices/detail.html", invoice=invoice, status_labels=STATUS_LABELS,
                           subscriber_no=mask(decrypt_str(invoice.subscriber_no_encrypted)))


def _save(form: InvoiceForm, invoice: Invoice, is_new: bool):
    services.fill_invoice(invoice, form)
    if is_new:
        invoice.user_id = current_user.id
        db.session.add(invoice)
    upload = form.attachment.data
    if upload and getattr(upload, "filename", ""):
        try:
            services.attach_file(invoice, upload)
        except uploads.UploadError as error:
            db.session.rollback()
            form.attachment.errors = [str(error)]
            return None
    db.session.flush()
    from ..detection.engine import analyze_invoice
    analyze_invoice(invoice)
    log_event("invoice_created" if is_new else "invoice_updated", user_id=current_user.id,
              details={"invoice_id": invoice.id, "type": invoice.invoice_type}, commit=False)
    db.session.commit()
    if invoice.is_flagged:
        flash("Bu fatura olağan dışı görünüyor; Uyarılar sayfasında ayrıntıları inceleyin.", "warning")
    return invoice


@bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    form = InvoiceForm()
    if form.validate_on_submit():
        invoice = _save(form, Invoice(), is_new=True)
        if invoice:
            flash("Fatura eklendi.", "success")
            return redirect(url_for("invoices.detail", invoice_id=invoice.id))
    return render_template("invoices/form.html", form=form, invoice=None), 400 if form.errors else 200


@bp.route("/<int:invoice_id>/edit", methods=["GET", "POST"])
@login_required
def edit(invoice_id: int):
    invoice = get_own_invoice(invoice_id)
    form = InvoiceForm(obj=invoice)
    if request.method == "GET":
        form.subscriber_no.data = decrypt_str(invoice.subscriber_no_encrypted) or ""
    if form.validate_on_submit():
        if _save(form, invoice, is_new=False):
            flash("Fatura güncellendi.", "success")
            return redirect(url_for("invoices.detail", invoice_id=invoice.id))
    return render_template("invoices/form.html", form=form, invoice=invoice), 400 if form.errors else 200


@bp.route("/<int:invoice_id>/pay", methods=["POST"])
@login_required
def pay(invoice_id: int):
    _require_csrf()
    invoice = get_own_invoice(invoice_id)
    if invoice.status == "paid":
        flash("Bu fatura zaten ödenmiş.", "info")
    else:
        services.mark_invoice_paid(invoice)
        log_event("invoice_paid", user_id=current_user.id, details={"invoice_id": invoice.id}, commit=False)
        db.session.commit()
        flash("Fatura ödendi olarak işaretlendi ve gider işlemi oluşturuldu.", "success")
    return redirect(request.referrer if request.referrer and "/invoices" in request.referrer
                    else url_for("invoices.index"))


@bp.route("/<int:invoice_id>/delete", methods=["POST"])
@login_required
def delete(invoice_id: int):
    _require_csrf()
    invoice = get_own_invoice(invoice_id)
    services.delete_invoice(invoice)
    log_event("invoice_deleted", user_id=current_user.id, details={"invoice_id": invoice_id}, commit=False)
    db.session.commit()
    flash("Fatura silindi.", "info")
    return redirect(url_for("invoices.index"))


@bp.route("/<int:invoice_id>/attachment")
@login_required
def attachment(invoice_id: int):
    invoice = get_own_invoice(invoice_id)
    if not invoice.attachment_path:
        abort(404)
    try:
        data = uploads.load_decrypted(invoice.attachment_path)
    except (OSError, uploads.UploadError):
        abort(404)
    log_event("attachment_downloaded", user_id=current_user.id, details={"invoice_id": invoice.id})
    # Content-Disposition: attachment → tarayıcıda çalıştırılmaz, indirilir (G10)
    return send_file(io.BytesIO(data), mimetype=invoice.attachment_mime, as_attachment=True,
                     download_name=invoice.attachment_original_name or "ek")
