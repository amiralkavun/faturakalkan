"""İş mantığı (route → servis fonksiyonu → model). Route'lar kısa kalır."""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import or_

from .config import CHANNELS
from .extensions import db
from .forms import parse_amount
from .models import Category, Invoice, Transaction, User, now, system_category
from .security import uploads
from .security.audit import log_event
from .security.crypto import encrypt_str

CSV_MAX_BYTES = 2 * 1024 * 1024
CSV_MAX_ROWS = 5000
CSV_COLUMNS = ["tarih", "tur", "kategori", "tutar", "aciklama", "isyeri", "kanal", "sehir"]
TYPE_ALIASES = {"gelir": "income", "income": "income", "gider": "expense", "expense": "expense"}
CHANNEL_ALIASES = {
    "kart": "card", "card": "card", "havale": "transfer", "eft": "transfer", "transfer": "transfer",
    "nakit": "cash", "cash": "cash", "online": "online", "internet": "online",
}
DATE_FORMATS = ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%d.%m.%Y %H:%M", "%Y-%m-%d", "%d.%m.%Y")


# ---------------------------------------------------------------- Kategoriler

def categories_for(user_id: int, kind: str | None = None) -> list[Category]:
    query = Category.query.filter(or_(Category.user_id.is_(None), Category.user_id == user_id))
    if kind:
        query = query.filter(Category.type == kind)
    return query.order_by(Category.type, Category.name).all()


def category_choices(user_id: int) -> list[tuple[int, str]]:
    labels = {"income": "Gelir", "expense": "Gider"}
    return [(c.id, f"{c.name} ({labels[c.type]})") for c in categories_for(user_id)]


# ---------------------------------------------------------------- Faturalar

def refresh_overdue(user_id: int) -> int:
    """Vadesi geçmiş ödenmemiş faturaları 'overdue' yapar."""
    count = (Invoice.query
             .filter(Invoice.user_id == user_id, Invoice.status == "unpaid", Invoice.due_date < date.today())
             .update({"status": "overdue"}, synchronize_session=False))
    if count:
        db.session.commit()
    return count


def _status_for_due_date(invoice: Invoice) -> None:
    if invoice.status != "paid":
        invoice.status = "overdue" if invoice.due_date < date.today() else "unpaid"


def fill_invoice(invoice: Invoice, form) -> None:
    invoice.invoice_type = form.invoice_type.data
    invoice.provider = form.provider.data.strip()
    if form.subscriber_no.data:
        invoice.subscriber_no_encrypted = encrypt_str(form.subscriber_no.data.strip())
    invoice.amount = form.amount.decimal
    invoice.period = form.period.data
    invoice.issue_date = form.issue_date.data
    invoice.due_date = form.due_date.data
    invoice.notes = (form.notes.data or "").strip() or None
    _status_for_due_date(invoice)


def attach_file(invoice: Invoice, file_storage) -> None:
    """Eki doğrular, şifreleyip kaydeder. Eski ek varsa siler. Hatalıysa UploadError fırlatır."""
    stored = uploads.save_encrypted(file_storage)
    uploads.delete_stored(invoice.attachment_path)
    invoice.attachment_path = stored.stored_name
    invoice.attachment_original_name = stored.original_name
    invoice.attachment_mime = stored.mime


def mark_invoice_paid(invoice: Invoice) -> Transaction:
    """Faturayı ödendi yapar ve otomatik olarak 'Fatura' kategorisinde gider işlemi oluşturur."""
    invoice.status = "paid"
    invoice.paid_at = now()
    transaction = Transaction(
        user_id=invoice.user_id, type="expense", category_id=system_category("Fatura").id,
        amount=invoice.amount, occurred_at=invoice.paid_at,
        description=f"{invoice.period} dönemi faturası", merchant=invoice.provider,
        channel="online", invoice_id=invoice.id, source="invoice",
    )
    db.session.add(transaction)
    return transaction


def delete_invoice(invoice: Invoice) -> None:
    uploads.delete_stored(invoice.attachment_path)
    Transaction.query.filter_by(invoice_id=invoice.id).update({"invoice_id": None})
    db.session.delete(invoice)


# ---------------------------------------------------------------- İşlemler

def fill_transaction(transaction: Transaction, form) -> None:
    transaction.type = form.type.data
    transaction.category_id = form.category_id.data
    transaction.amount = form.amount.decimal
    transaction.occurred_at = form.occurred_at.data
    transaction.description = (form.description.data or "").strip() or None
    transaction.merchant = (form.merchant.data or "").strip() or None
    transaction.channel = form.channel.data
    transaction.city = (form.city.data or "").strip() or None


def category_matches_type(user_id: int, category_id: int, kind: str) -> bool:
    category = db.session.get(Category, category_id)
    return (category is not None and category.type == kind
            and (category.user_id is None or category.user_id == user_id))


@dataclass
class CsvResult:
    transactions: list[Transaction] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def _parse_datetime(text: str) -> datetime | None:
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text.strip(), fmt)
        except ValueError:
            continue
    return None


def parse_transactions_csv(raw: bytes, user: User) -> CsvResult:
    """CSV'yi doğrular. Tek bir satır bile hatalıysa hiçbir şey içe aktarılmaz."""
    result = CsvResult()
    if len(raw) > CSV_MAX_BYTES:
        result.errors.append("CSV dosyası en fazla 2 MB olabilir.")
        return result
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        result.errors.append("Dosya UTF-8 kodlamalı bir CSV olmalı.")
        return result
    sample = text[:2048]
    delimiter = ";" if sample.count(";") > sample.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    headers = [h.strip().lower() for h in (reader.fieldnames or [])]
    missing = [c for c in ("tarih", "tur", "kategori", "tutar") if c not in headers]
    if missing:
        result.errors.append(f"Eksik kolon(lar): {', '.join(missing)}. Örnek şablonu kullanın.")
        return result

    categories = {(c.name.lower(), c.type): c for c in categories_for(user.id)}
    for line_no, row in enumerate(reader, start=2):
        if line_no - 1 > CSV_MAX_ROWS:
            result.errors.append(f"En fazla {CSV_MAX_ROWS} satır içe aktarılabilir.")
            break
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items() if k}
        if not any(row.values()):
            continue
        problems = []
        occurred_at = _parse_datetime(row.get("tarih", ""))
        kind = TYPE_ALIASES.get(row.get("tur", "").lower())
        amount = parse_amount(row.get("tutar"))
        channel = CHANNEL_ALIASES.get(row.get("kanal", "").lower() or "card")
        if occurred_at is None:
            problems.append("tarih geçersiz (ör. 2026-03-15 14:30)")
        if kind is None:
            problems.append("tür 'gelir' veya 'gider' olmalı")
        if amount is None:
            problems.append("tutar geçersiz")
        if channel is None:
            problems.append(f"kanal şunlardan biri olmalı: {', '.join(CHANNELS)}")
        if problems:
            result.errors.append(f"Satır {line_no}: " + "; ".join(problems))
            if len(result.errors) >= 20:
                result.errors.append("Çok fazla hata var, ilk 20 hata gösterildi.")
                break
            continue
        category = categories.get((row.get("kategori", "").lower(), kind)) or \
            categories[("diğer gelir" if kind == "income" else "diğer gider", kind)]
        result.transactions.append(Transaction(
            user_id=user.id, type=kind, category_id=category.id, amount=amount, occurred_at=occurred_at,
            description=row.get("aciklama", "")[:255] or None, merchant=row.get("isyeri", "")[:128] or None,
            channel=channel, city=row.get("sehir", "")[:64] or None, source="csv",
        ))
    if result.errors:
        result.transactions = []
    return result


# ---------------------------------------------------------------- CSV dışa aktarma

def csv_safe(value) -> str:
    """CSV/Formula injection koruması: =, +, -, @ ile başlayan hücreler Excel'de formül olarak çalışmasın."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def money_text(value: Decimal) -> str:
    return f"{Decimal(value):.2f}".replace(".", ",")
