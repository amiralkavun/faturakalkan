"""İş mantığı (route → servis fonksiyonu → model). Route'lar kısa kalır."""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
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


# ---------------------------------------------------------------- Panel ve analiz

from collections import defaultdict  # noqa: E402

from sqlalchemy import func  # noqa: E402

from .models import Alert  # noqa: E402

TR_MONTHS = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
UPCOMING_DAYS = 14


def month_start(year: int, month: int) -> datetime:
    return datetime(year, month, 1)


def add_months(year: int, month: int, delta: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + delta
    return index // 12, index % 12 + 1


def month_bounds(year: int, month: int) -> tuple[datetime, datetime]:
    ny, nm = add_months(year, month, 1)
    return month_start(year, month), month_start(ny, nm)


def last_n_months(n: int, today: date | None = None) -> list[tuple[int, int]]:
    today = today or date.today()
    return [add_months(today.year, today.month, -i) for i in range(n - 1, -1, -1)]


def month_label(year: int, month: int) -> str:
    return f"{TR_MONTHS[month - 1]} {year}"


def _to_decimal(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def totals_between(user_id: int, start: datetime, end: datetime) -> dict[str, Decimal]:
    rows = (db.session.query(Transaction.type, func.sum(Transaction.amount))
            .filter(Transaction.user_id == user_id, Transaction.occurred_at >= start, Transaction.occurred_at < end)
            .group_by(Transaction.type).all())
    totals = {"income": Decimal("0.00"), "expense": Decimal("0.00")}
    for kind, amount in rows:
        totals[kind] = _to_decimal(amount)
    totals["net"] = totals["income"] - totals["expense"]
    return totals


def monthly_series(user_id: int, months: int = 12) -> list[dict]:
    series = []
    for year, month in last_n_months(months):
        start, end = month_bounds(year, month)
        totals = totals_between(user_id, start, end)
        rate = (totals["net"] / totals["income"] * 100) if totals["income"] else None
        series.append({"label": month_label(year, month), "key": f"{year:04d}-{month:02d}", **totals,
                       "savings_rate": rate})
    return series


def category_totals(user_id: int, start: datetime, end: datetime, kind: str = "expense") -> dict[str, Decimal]:
    rows = (db.session.query(Category.name, func.sum(Transaction.amount))
            .join(Category, Category.id == Transaction.category_id)
            .filter(Transaction.user_id == user_id, Transaction.type == kind,
                    Transaction.occurred_at >= start, Transaction.occurred_at < end)
            .group_by(Category.name).all())
    return {name: _to_decimal(amount) for name, amount in sorted(rows, key=lambda r: -(r[1] or 0))}


def dashboard_data(user_id: int) -> dict:
    refresh_overdue(user_id)
    today = date.today()
    start, end = month_bounds(today.year, today.month)
    series = monthly_series(user_id)
    categories = category_totals(user_id, start, end)
    upcoming = (Invoice.query.filter(Invoice.user_id == user_id, Invoice.status == "unpaid",
                                     Invoice.due_date <= today + timedelta(days=UPCOMING_DAYS))
                .order_by(Invoice.due_date).all())
    overdue = (Invoice.query.filter_by(user_id=user_id, status="overdue").order_by(Invoice.due_date).all())
    alerts = (Alert.query.filter_by(user_id=user_id, status="open")
              .order_by(Alert.created_at.desc()).limit(5).all())
    return {
        "month": totals_between(user_id, start, end),
        "month_label": month_label(today.year, today.month),
        "upcoming": upcoming,
        "overdue": overdue,
        "alerts": alerts,
        "open_alert_count": Alert.query.filter_by(user_id=user_id, status="open").count(),
        "chart_monthly": {
            "labels": [m["label"] for m in series],
            "datasets": [
                {"label": "Gelir", "data": [float(m["income"]) for m in series], "color": "#2a9d8f"},
                {"label": "Gider", "data": [float(m["expense"]) for m in series], "color": "#c0392b"},
            ],
        },
        "chart_categories": {
            "labels": list(categories.keys()),
            "datasets": [{"label": "Gider", "data": [float(v) for v in categories.values()]}],
        },
    }


def analysis_data(user_id: int) -> dict:
    today = date.today()
    series = monthly_series(user_id)
    this_start, this_end = month_bounds(today.year, today.month)
    py, pm = add_months(today.year, today.month, -1)
    prev_start, prev_end = month_bounds(py, pm)
    three_y, three_m = add_months(today.year, today.month, -3)
    this_month = category_totals(user_id, this_start, this_end)
    prev_month = category_totals(user_id, prev_start, prev_end)
    three_months = category_totals(user_id, month_start(three_y, three_m), this_start)
    names = sorted(set(this_month) | set(prev_month) | set(three_months),
                   key=lambda n: -(this_month.get(n, 0) + prev_month.get(n, 0)))
    comparison = []
    for name in names:
        current, previous = this_month.get(name, Decimal(0)), prev_month.get(name, Decimal(0))
        change = ((current - previous) / previous * 100) if previous else None
        comparison.append({"name": name, "current": current, "previous": previous,
                           "avg3": (three_months.get(name, Decimal(0)) / 3).quantize(Decimal("0.01")),
                           "change": change})

    year_ago = month_start(*add_months(today.year, today.month, -11))
    merchants = (db.session.query(Transaction.merchant, func.sum(Transaction.amount), func.count(Transaction.id))
                 .filter(Transaction.user_id == user_id, Transaction.type == "expense",
                         Transaction.merchant.isnot(None), Transaction.occurred_at >= year_ago)
                 .group_by(Transaction.merchant).order_by(func.sum(Transaction.amount).desc()).limit(10).all())

    invoice_years: dict[str, dict[int, Decimal]] = defaultdict(lambda: defaultdict(lambda: Decimal("0.00")))
    years = [today.year - 1, today.year]
    for inv in Invoice.query.filter(Invoice.user_id == user_id, Invoice.period >= f"{years[0]}-01").all():
        year = int(inv.period[:4])
        if year in years:
            invoice_years[inv.invoice_type][year] += Decimal(inv.amount)
    from .config import INVOICE_TYPES
    invoice_rows = [{"type": INVOICE_TYPES[t], **{str(y): invoice_years[t][y] for y in years}}
                    for t in INVOICE_TYPES if t in invoice_years]
    return {
        "series": series,
        "comparison": comparison,
        "this_label": month_label(today.year, today.month),
        "prev_label": month_label(py, pm),
        "merchants": [{"name": m, "total": _to_decimal(t), "count": c} for m, t, c in merchants],
        "invoice_rows": invoice_rows,
        "years": [str(y) for y in years],
        "chart_comparison": {
            "labels": [c["name"] for c in comparison],
            "datasets": [
                {"label": month_label(py, pm), "data": [float(c["previous"]) for c in comparison], "color": "#6c757d"},
                {"label": month_label(today.year, today.month), "data": [float(c["current"]) for c in comparison],
                 "color": "#12355b"},
            ],
        },
        "chart_invoices": {
            "labels": [r["type"] for r in invoice_rows],
            "datasets": [{"label": y, "data": [float(r[y]) for r in invoice_rows]} for y in [str(y) for y in years]],
        },
    }


# ---------------------------------------------------------------- Rapor (CSV dışa aktarma)

def export_transactions_csv(user_id: int, year: int, month: int) -> str:
    start, end = month_bounds(year, month)
    rows = (Transaction.query.filter(Transaction.user_id == user_id, Transaction.occurred_at >= start,
                                     Transaction.occurred_at < end)
            .order_by(Transaction.occurred_at).all())
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["tarih", "tur", "kategori", "tutar", "aciklama", "isyeri", "kanal", "sehir", "risk_skoru",
                     "supheli"])
    for t in rows:
        writer.writerow([t.occurred_at.strftime("%Y-%m-%d %H:%M"), "gelir" if t.type == "income" else "gider",
                         csv_safe(t.category.name), money_text(t.amount), csv_safe(t.description),
                         csv_safe(t.merchant), t.channel, csv_safe(t.city),
                         f"{t.risk_score:.2f}" if t.risk_score is not None else "", "evet" if t.is_flagged else ""])
    return "﻿" + buffer.getvalue()  # BOM: Excel Türkçe karakterleri doğru göstersin


def export_invoices_csv(user_id: int, year: int, month: int) -> str:
    rows = (Invoice.query.filter_by(user_id=user_id, period=f"{year:04d}-{month:02d}")
            .order_by(Invoice.due_date).all())
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(["donem", "tur", "saglayici", "tutar", "duzenlenme", "son_odeme", "durum", "odeme_tarihi"])
    for inv in rows:
        writer.writerow([inv.period, inv.invoice_type, csv_safe(inv.provider), money_text(inv.amount),
                         inv.issue_date.isoformat(), inv.due_date.isoformat(), inv.status,
                         inv.paid_at.strftime("%Y-%m-%d %H:%M") if inv.paid_at else ""])
    return "﻿" + buffer.getvalue()
