"""Panel toplamları, analiz sayfası ve CSV dışa aktarma."""
from datetime import date, datetime, timedelta
from decimal import Decimal

from app.extensions import db
from app.models import Category, Invoice, Transaction, User
from app.services import csv_safe


def _add(app, username, kind, category, amount, when, merchant=None):
    with app.app_context():
        user = User.query.filter_by(username=username).one()
        cat = Category.query.filter_by(name=category, user_id=None).one()
        db.session.add(Transaction(user_id=user.id, type=kind, category_id=cat.id, amount=Decimal(amount),
                                   occurred_at=when, merchant=merchant, channel="card", source="manual"))
        db.session.commit()


def test_dashboard_month_totals(demo_client, app):
    now = datetime.now().replace(day=1, hour=12)
    _add(app, "demo", "income", "Maaş", "30000.00", now)
    _add(app, "demo", "expense", "Market", "1250.40", now)
    _add(app, "demo", "expense", "Restoran", "349.60", now)
    _add(app, "demo2", "expense", "Market", "99999.00", now)          # başka kullanıcı sayılmaz
    _add(app, "demo", "expense", "Market", "5000.00", now - timedelta(days=40))  # geçen ay sayılmaz
    html = demo_client.get("/").get_data(as_text=True)
    assert "30.000,00 ₺" in html
    assert "1.600,00 ₺" in html          # gider
    assert "28.400,00 ₺" in html         # net
    assert "99.999" not in html


def test_dashboard_lists_upcoming_and_overdue(demo_client, app):
    today = date.today()
    with app.app_context():
        uid = User.query.filter_by(username="demo").one().id
        for provider, due in [("Yakın Su", today + timedelta(days=3)), ("Geç İnternet", today - timedelta(days=5)),
                              ("Uzak Doğalgaz", today + timedelta(days=60))]:
            db.session.add(Invoice(user_id=uid, invoice_type="water", provider=provider, amount=Decimal("100"),
                                   period=today.strftime("%Y-%m"), issue_date=today - timedelta(days=20), due_date=due))
        db.session.commit()
    html = demo_client.get("/").get_data(as_text=True)
    assert "Yakın Su" in html and "Geç İnternet" in html and "Gecikmiş" in html
    assert "Uzak Doğalgaz" not in html


def test_analysis_page(demo_client, app):
    now = datetime.now().replace(day=2, hour=12)
    _add(app, "demo", "expense", "Market", "400", now, merchant="Mahalle Market")
    _add(app, "demo", "expense", "Market", "600", now, merchant="Mahalle Market")
    response = demo_client.get("/analysis")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Mahalle Market" in html and "1.000,00 ₺" in html


def test_csv_export_month(demo_client, app):
    when = datetime(2026, 3, 10, 9, 30)
    _add(app, "demo", "expense", "Market", "123.45", when, merchant="=HYPERLINK(\"http://kotu\")")
    _add(app, "demo", "expense", "Market", "50", datetime(2026, 4, 1, 9, 0))
    response = demo_client.get("/reports/export?month=2026-03&kind=transactions")
    assert response.status_code == 200
    assert response.headers["Content-Disposition"].startswith("attachment")
    text = response.get_data(as_text=True)
    assert "123,45" in text and "50,00" not in text
    assert "'=HYPERLINK" in text           # formül enjeksiyonu kaçışlandı
    assert demo_client.get("/reports/export?month=bozuk").status_code == 400


def test_csv_safe():
    assert csv_safe("=1+1") == "'=1+1"
    assert csv_safe("@SUM(A1)") == "'@SUM(A1)"
    assert csv_safe("Market") == "Market"
    assert csv_safe(None) == ""
