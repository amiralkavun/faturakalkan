"""Demo kullanıcılar ve verileri oluşturur (Bölüm 7, "Demo verisi").

  admin / Kalkan!Yonetim2026   → yönetici
  demo  / Fatura!Takip2026    → 12 aylık fatura ve işlem geçmişi + birkaç şüpheli işlem ve anormal fatura
  demo2 / Butce!Plan2026   → IDOR testi ve sunum için ikinci kullanıcı

Veritabanında kullanıcı varsa hiçbir şey yapmaz (tekrar çalıştırmak güvenlidir).
Kullanım:  python -m scripts.demo_verisi
"""
from __future__ import annotations

import io
import random
import sys
from datetime import date, datetime, timedelta
from decimal import Decimal

import numpy as np
from werkzeug.datastructures import FileStorage

from app import create_app
from app.detection.engine import analyze_invoice, analyze_transactions
from app.extensions import db
from app.models import Alert, Category, Invoice, LoginAttempt, Transaction, User
from app.security import uploads
from app.security.audit import log_event
from app.security.crypto import encrypt_str
from app.security.passwords import hash_password
from ml.generate_data import generate_user_data, inject_invoice_scenario, inject_tx_scenario, make_user

DEMO_SEED = 2026
ACCOUNTS = [
    ("admin", "admin@faturakalkan.local", "Kalkan!Yonetim2026", "admin"),
    ("demo", "demo@faturakalkan.local", "Fatura!Takip2026", "user"),
    ("demo2", "demo2@faturakalkan.local", "Butce!Plan2026", "user"),
]
SAMPLE_PDF = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
              b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 144]/Contents 4 0 R/Resources<<>>>>endobj\n"
              b"4 0 obj<</Length 52>>stream\nBT /F1 18 Tf 30 70 Td (FaturaKalkan ornek fatura) Tj ET\nendstream\n"
              b"endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n")


def _create_users() -> dict[str, User]:
    users = {}
    for username, email, password, role in ACCOUNTS:
        user = User(username=username, email=email, password_hash=hash_password(password), role=role)
        db.session.add(user)
        db.session.flush()
        log_event("user_registered", user_id=user.id, details={"username": username, "source": "demo"},
                  ip="127.0.0.1", commit=False)
        users[username] = user
    db.session.commit()
    return users


def _store_history(user: User, ctx, today: date, rng: random.Random) -> tuple[list[Transaction], list[Invoice]]:
    categories = {c.name: c.id for c in Category.query.filter_by(user_id=None).all()}
    invoices: list[Invoice] = []
    for item in sorted(ctx.invoices, key=lambda r: r["issue_date"]):
        due = item["due_date"]
        invoice = Invoice(
            user_id=user.id, invoice_type=item["invoice_type"], provider=item["provider"],
            subscriber_no_encrypted=encrypt_str(f"{rng.randint(10**9, 10**10 - 1)}"),
            amount=Decimal(str(item["amount"])), period=item["period"],
            issue_date=item["issue_date"], due_date=due,
            status="unpaid" if due >= today else "overdue",
        )
        invoices.append(invoice)
        db.session.add(invoice)
    db.session.flush()

    transactions: list[Transaction] = []
    by_payment = {(inv.provider, f"{inv.amount:.2f}"): inv for inv in invoices}
    for row in sorted(ctx.rows, key=lambda r: r["occurred_at"]):
        if row["occurred_at"].date() >= today:
            continue
        tx = Transaction(
            user_id=user.id, type=row["type"], category_id=categories[row["category"]],
            amount=Decimal(str(row["amount"])), occurred_at=row["occurred_at"], merchant=row["merchant"],
            description=None, channel=row["channel"], city=row["city"], source="manual",
        )
        if row["category"] == "Fatura":
            invoice = by_payment.get((row["merchant"], f"{row['amount']:.2f}"))
            if invoice is not None and invoice.status != "paid":
                invoice.status, invoice.paid_at = "paid", row["occurred_at"]
                tx.invoice_id, tx.source = invoice.id, "invoice"
                tx.description = f"{invoice.period} dönemi faturası"
        transactions.append(tx)
        db.session.add(tx)
    db.session.flush()
    return transactions, invoices


def _seed_demo_user(user: User, today: date) -> None:
    np_rng = np.random.default_rng(DEMO_SEED)
    rng = random.Random(DEMO_SEED)
    start = today - timedelta(days=365)
    ctx = make_user(np_rng, user.id, profile="employee", home_city="Ankara")
    ctx.rent = 18500.0
    generate_user_data(np_rng, ctx, start, today, tx_events=0, invoice_events=0)
    # Son haftalarda birkaç dolandırıcılık olayı (uyarı ekranı dolu görünsün)
    recent_start, recent_end = today - timedelta(days=21), today - timedelta(days=1)
    for scenario in ["card_testing", "card_theft_burst", "duplicate_charge", "account_takeover_transfer"]:
        inject_tx_scenario(np_rng, ctx, scenario, recent_start, recent_end)
    inject_tx_scenario(np_rng, ctx, "card_theft_burst", today - timedelta(days=90), today - timedelta(days=60))
    _make_recent_invoice_anomalies(np_rng, ctx, today)

    transactions, invoices = _store_history(user, ctx, today, rng)
    _make_one_overdue(invoices, transactions, today)
    for invoice in invoices:
        analyze_invoice(invoice)
    analyze_transactions(user.id, [t for t in transactions if t.id is not None])
    db.session.flush()

    # Uyarı tarihleri ilgili kaydın tarihine çekilir; eski uyarılara örnek geri bildirim verilir
    fraud_keys = {(r["occurred_at"], r["merchant"], round(r["amount"], 2)) for r in ctx.rows if r["is_fraud"]}
    for alert in Alert.query.filter_by(user_id=user.id).all():
        tx = db.session.get(Transaction, alert.related_transaction_id) if alert.related_transaction_id else None
        inv = db.session.get(Invoice, alert.related_invoice_id) if alert.related_invoice_id else None
        when = tx.occurred_at if tx else datetime.combine(inv.issue_date, datetime.min.time()) + timedelta(hours=9)
        alert.created_at = when
        if when.date() < today - timedelta(days=30):
            is_fraud = tx is not None and (tx.occurred_at, tx.merchant, round(float(tx.amount), 2)) in fraud_keys
            alert.status = "confirmed_fraud" if is_fraud else "false_positive"
            if tx is not None:
                tx.is_flagged = is_fraud

    # Bir faturaya örnek PDF eki (şifreli saklanır)
    latest = max(invoices, key=lambda i: i.issue_date)
    uploads_file = FileStorage(stream=io.BytesIO(SAMPLE_PDF), filename="elektrik_faturasi.pdf")
    stored = uploads.save_encrypted(uploads_file)
    latest.attachment_path, latest.attachment_original_name, latest.attachment_mime = (
        stored.stored_name, stored.original_name, stored.mime)
    latest.notes = "Sayaç okuması: 14.235 kWh. Otomatik ödeme talimatı verilecek."


def _make_one_overdue(invoices: list[Invoice], transactions: list[Transaction], today: date) -> None:
    """Panelde 'gecikmiş fatura' örneği: son telefon faturası ödenmemiş ve vadesi geçmiş olsun."""
    phone = [inv for inv in invoices if inv.invoice_type == "phone" and inv.status == "paid"]
    if not phone:
        return
    invoice = max(phone, key=lambda i: i.issue_date)
    for tx in [t for t in transactions if t.invoice_id == invoice.id]:
        transactions.remove(tx)
        db.session.delete(tx)
    invoice.status, invoice.paid_at = "overdue", None
    invoice.due_date = today - timedelta(days=3)
    invoice.issue_date = min(invoice.issue_date, invoice.due_date - timedelta(days=10))


def _make_recent_invoice_anomalies(np_rng, ctx, today: date) -> None:
    """Son dönemdeki elektrik faturasını şişirir ve sahte bir sağlayıcı faturası ekler."""
    electricity = [inv for inv in ctx.invoices if inv["invoice_type"] == "electricity"]
    if electricity:
        last = max(electricity, key=lambda i: i["issue_date"])
        last["amount"] = round(last["amount"] * 3.1, 2)
        last["is_fraud"], last["scenario"] = 1, "inflated_invoice"
    gas = [inv for inv in ctx.invoices if inv["invoice_type"] == "natural_gas"]
    if gas:
        model = max(gas, key=lambda i: i["issue_date"])
        issue = today - timedelta(days=4)
        ctx.invoices.append({**model, "provider": "Hızlı Enerji Tahsilat Ltd.", "amount": round(model["amount"] * 1.4, 2),
                             "issue_date": issue, "due_date": today + timedelta(days=6),
                             "period": issue.strftime("%Y-%m"), "is_fraud": 1, "scenario": "fake_provider_invoice"})
    else:
        inject_invoice_scenario(np_rng, ctx, "fake_provider_invoice")


def _seed_demo2_user(user: User, today: date) -> None:
    np_rng = np.random.default_rng(DEMO_SEED + 1)
    ctx = make_user(np_rng, user.id, profile="student", home_city="İzmir")
    generate_user_data(np_rng, ctx, today - timedelta(days=75), today, tx_events=0, invoice_events=0)
    transactions, invoices = _store_history(user, ctx, today, random.Random(DEMO_SEED + 1))
    for invoice in invoices:
        analyze_invoice(invoice)
    analyze_transactions(user.id, transactions)


def _login_history(users: dict[str, User]) -> None:
    """Güvenlik ayarlarındaki "son 10 giriş" tablosu için örnek başarılı girişler."""
    agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
    for username, user in users.items():
        for days_ago in (9, 5, 2):
            db.session.add(LoginAttempt(username_tried=username, user_id=user.id, ip_address="127.0.0.1",
                                        user_agent=agent, success=True,
                                        created_at=datetime.now() - timedelta(days=days_ago, hours=3)))


def seed(app) -> bool:
    with app.app_context():
        if User.query.first() is not None:
            print("Veritabanında kullanıcılar zaten var; demo verisi eklenmedi.")
            return False
        today = date.today()
        users = _create_users()
        _seed_demo_user(users["demo"], today)
        _seed_demo2_user(users["demo2"], today)
        _login_history(users)
        db.session.commit()
        stats = {name: (Transaction.query.filter_by(user_id=u.id).count(),
                        Invoice.query.filter_by(user_id=u.id).count(),
                        Alert.query.filter_by(user_id=u.id).count()) for name, u in users.items()}
        for name, (tx, inv, alerts) in stats.items():
            print(f"  {name:6s}: {tx} işlem, {inv} fatura, {alerts} uyarı")
        return True


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    app = create_app()
    if seed(app):
        print("Demo verisi oluşturuldu. Giriş bilgileri README.md dosyasındadır.")


if __name__ == "__main__":
    main()
