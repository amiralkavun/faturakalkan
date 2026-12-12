"""Gelir/gider işlemleri: liste, filtre, manuel ekleme, CSV içe aktarma."""
from __future__ import annotations

from datetime import datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from .. import services
from ..detection.engine import analyze_transactions
from ..extensions import db
from ..forms import ConfirmForm, CsvImportForm, TransactionForm
from ..models import Transaction
from ..security.audit import log_event

bp = Blueprint("transactions", __name__, url_prefix="/transactions")

PAGE_SIZE = 50


def get_own_transaction(transaction_id: int) -> Transaction:
    """IDOR koruması (G9)."""
    transaction = Transaction.query.filter_by(id=transaction_id, user_id=current_user.id).first()
    if transaction is None:
        abort(404)
    return transaction


def _filtered_query(args):
    query = Transaction.query.filter_by(user_id=current_user.id)
    if args.get("type") in ("income", "expense"):
        query = query.filter(Transaction.type == args["type"])
    if args.get("category", type=int):
        query = query.filter(Transaction.category_id == args.get("category", type=int))
    if args.get("q", "").strip():
        term = f"%{args['q'].strip()}%"
        query = query.filter(or_(Transaction.description.ilike(term), Transaction.merchant.ilike(term)))
    month = args.get("month", "").strip()
    if month:
        try:
            start = datetime.strptime(month, "%Y-%m")
        except ValueError:
            start = None
        if start:
            end = datetime(start.year + (start.month == 12), start.month % 12 + 1, 1)
            query = query.filter(Transaction.occurred_at >= start, Transaction.occurred_at < end)
    if args.get("flagged") == "1":
        query = query.filter(Transaction.is_flagged.is_(True))
    return query


@bp.route("/")
@login_required
def index():
    page = max(request.args.get("page", 1, type=int), 1)
    query = _filtered_query(request.args)
    total = query.count()
    items = (query.order_by(Transaction.occurred_at.desc(), Transaction.id.desc())
             .offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all())
    pages = max((total + PAGE_SIZE - 1) // PAGE_SIZE, 1)
    return render_template("transactions/index.html", items=items, total=total, page=page, pages=pages,
                           categories=services.categories_for(current_user.id), args=request.args,
                           action_form=ConfirmForm())


def _form_with_choices(**kwargs) -> TransactionForm:
    form = TransactionForm(**kwargs)
    form.category_id.choices = services.category_choices(current_user.id)
    return form


def _valid_category(form: TransactionForm) -> bool:
    if services.category_matches_type(current_user.id, form.category_id.data, form.type.data):
        return True
    form.category_id.errors = ["Kategori, seçilen türle (gelir/gider) uyumlu olmalı."]
    return False


@bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    form = _form_with_choices()
    if request.method == "GET":
        form.occurred_at.data = datetime.now().replace(second=0, microsecond=0)
    if form.validate_on_submit() and _valid_category(form):
        transaction = Transaction(user_id=current_user.id, source="manual")
        services.fill_transaction(transaction, form)
        db.session.add(transaction)
        db.session.flush()
        analyze_transactions(current_user.id, [transaction])
        log_event("transaction_created", user_id=current_user.id, details={"transaction_id": transaction.id},
                  commit=False)
        db.session.commit()
        if transaction.is_flagged:
            flash("Bu işlem şüpheli görünüyor ve bir güvenlik uyarısı oluşturuldu.", "warning")
        else:
            flash("İşlem eklendi.", "success")
        return redirect(url_for("transactions.index"))
    return render_template("transactions/form.html", form=form, item=None), 400 if form.errors else 200


@bp.route("/<int:transaction_id>/edit", methods=["GET", "POST"])
@login_required
def edit(transaction_id: int):
    transaction = get_own_transaction(transaction_id)
    form = _form_with_choices(obj=transaction)
    if form.validate_on_submit() and _valid_category(form):
        services.fill_transaction(transaction, form)
        log_event("transaction_updated", user_id=current_user.id, details={"transaction_id": transaction.id},
                  commit=False)
        db.session.commit()
        flash("İşlem güncellendi.", "success")
        return redirect(url_for("transactions.index"))
    return render_template("transactions/form.html", form=form, item=transaction), 400 if form.errors else 200


@bp.route("/<int:transaction_id>/delete", methods=["POST"])
@login_required
def delete(transaction_id: int):
    if not ConfirmForm().validate_on_submit():
        abort(400)
    transaction = get_own_transaction(transaction_id)
    db.session.delete(transaction)
    log_event("transaction_deleted", user_id=current_user.id, details={"transaction_id": transaction_id},
              commit=False)
    db.session.commit()
    flash("İşlem silindi.", "info")
    return redirect(url_for("transactions.index"))


@bp.route("/import", methods=["GET", "POST"])
@login_required
def import_csv():
    form = CsvImportForm()
    errors: list[str] = []
    if form.validate_on_submit():
        raw = form.file.data.read(services.CSV_MAX_BYTES + 1)
        result = services.parse_transactions_csv(raw, current_user)
        errors = result.errors
        if not errors and not result.transactions:
            errors = ["Dosyada içe aktarılacak satır bulunamadı."]
        if not errors:
            db.session.add_all(result.transactions)
            db.session.flush()
            flagged = analyze_transactions(current_user.id, result.transactions)
            log_event("transactions_imported", user_id=current_user.id,
                      details={"count": len(result.transactions), "flagged": flagged}, commit=False)
            db.session.commit()
            flash(f"{len(result.transactions)} işlem içe aktarıldı. Şüpheli bulunan: {flagged}.",
                  "warning" if flagged else "success")
            return redirect(url_for("transactions.index"))
    return render_template("transactions/import.html", form=form, errors=errors), 400 if errors else 200
