"""Faturalar, işlemler, dosya yükleme (G10), şifreli alanlar (G11), IDOR (G9), XSS (G8), SQLi (G7)."""
import io
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from app.extensions import db
from app.models import Invoice, Transaction, User

PDF_BYTES = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
EXE_BYTES = b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * 64


def invoice_data(**overrides):
    today = date.today()
    data = {
        "invoice_type": "electricity", "provider": "Örnek Elektrik Dağıtım A.Ş.", "subscriber_no": "1234567890",
        "amount": "845,60", "period": today.strftime("%Y-%m"), "issue_date": today.isoformat(),
        "due_date": (today + timedelta(days=10)).isoformat(), "notes": "",
    }
    data.update(overrides)
    return data


def create_invoice(client, attachment=None, **overrides):
    data = invoice_data(**overrides)
    if attachment is not None:
        data["attachment"] = attachment
    return client.post("/invoices/new", data=data, content_type="multipart/form-data")


def only_invoice(app, username="demo") -> Invoice:
    with app.app_context():
        user = User.query.filter_by(username=username).one()
        return Invoice.query.filter_by(user_id=user.id).order_by(Invoice.id.desc()).first()


def db_dump(app) -> str:
    conn = sqlite3.connect(app.config["SQLALCHEMY_DATABASE_URI"].replace("sqlite:///", ""))
    dump = "\n".join(conn.iterdump())
    conn.close()
    return dump


# ------------------------------------------------------------------ Fonksiyonel

def test_create_invoice_and_mark_paid_creates_expense(demo_client, app):
    response = create_invoice(demo_client)
    assert response.status_code == 302
    invoice = only_invoice(app)
    assert str(invoice.amount) == "845.60" and invoice.status == "unpaid"
    demo_client.post(f"/invoices/{invoice.id}/pay")
    with app.app_context():
        invoice = db.session.get(Invoice, invoice.id)
        assert invoice.status == "paid" and invoice.paid_at is not None
        tx = Transaction.query.filter_by(invoice_id=invoice.id).one()
        assert tx.type == "expense" and tx.category.name == "Fatura" and tx.amount == invoice.amount
        assert tx.source == "invoice"


def test_overdue_status(demo_client, app):
    past = date.today() - timedelta(days=40)
    create_invoice(demo_client, issue_date=past.isoformat(), due_date=(past + timedelta(days=10)).isoformat())
    assert only_invoice(app).status == "overdue"
    with app.app_context():
        inv = Invoice.query.one()
        inv.status = "unpaid"
        db.session.commit()
    demo_client.get("/invoices/")
    assert only_invoice(app).status == "overdue"


def test_invalid_invoice_rejected(demo_client, app):
    response = create_invoice(demo_client, amount="-5", period="2026-13")
    assert response.status_code == 400
    assert only_invoice(app) is None


def test_amount_is_decimal(demo_client, app):
    create_invoice(demo_client, amount="1.234,56")
    invoice = only_invoice(app)
    from decimal import Decimal
    assert invoice.amount == Decimal("1234.56")


# ------------------------------------------------------------------ G11: Şifreli alanlar

def test_subscriber_number_encrypted_at_rest(demo_client, app):
    create_invoice(demo_client, subscriber_no="99887766554433")
    invoice = only_invoice(app)
    assert "99887766554433" not in (invoice.subscriber_no_encrypted or "")
    assert "99887766554433" not in db_dump(app)
    page = demo_client.get(f"/invoices/{invoice.id}").get_data(as_text=True)
    assert "4433" in page and "99887766554433" not in page   # ekranda maskeli


def test_keys_live_in_instance_folder(app):
    instance = Path(app.instance_path)
    assert (instance / "fernet.key").exists() and (instance / "secret_key").exists()


# ------------------------------------------------------------------ G10: Dosya yükleme

def test_valid_pdf_upload_is_encrypted_on_disk_and_downloadable(demo_client, app):
    create_invoice(demo_client, attachment=(io.BytesIO(PDF_BYTES), "fatura.pdf"))
    invoice = only_invoice(app)
    assert invoice.attachment_path and invoice.attachment_mime == "application/pdf"
    stored = Path(app.config["UPLOAD_DIR"]) / invoice.attachment_path
    raw = stored.read_bytes()
    assert not raw.startswith(b"%PDF") and PDF_BYTES not in raw
    response = demo_client.get(f"/invoices/{invoice.id}/attachment")
    assert response.status_code == 200 and response.data == PDF_BYTES
    assert response.headers["Content-Disposition"].startswith("attachment")


def test_exe_renamed_to_pdf_rejected(demo_client, app):
    response = create_invoice(demo_client, attachment=(io.BytesIO(EXE_BYTES), "fatura.pdf"))
    assert response.status_code == 400
    assert "dosya imzası" in response.get_data(as_text=True)
    assert only_invoice(app) is None


def test_disallowed_extension_rejected(demo_client, app):
    for name in ["zararli.exe", "script.html", "resim.svg", "fatura.pdf.php"]:
        response = create_invoice(demo_client, attachment=(io.BytesIO(PDF_BYTES), name))
        assert response.status_code == 400
    assert only_invoice(app) is None


def test_extension_signature_mismatch_rejected(demo_client, app):
    response = create_invoice(demo_client, attachment=(io.BytesIO(PNG_BYTES), "belge.pdf"))
    assert response.status_code == 400


def test_oversized_file_rejected(demo_client, app):
    big = PDF_BYTES + b"0" * (6 * 1024 * 1024)
    response = create_invoice(demo_client, attachment=(io.BytesIO(big), "buyuk.pdf"))
    assert response.status_code in (400, 413)
    assert only_invoice(app) is None


def test_path_traversal_name_not_used_on_disk(demo_client, app):
    create_invoice(demo_client, attachment=(io.BytesIO(PDF_BYTES), "../../etc/passwd.pdf"))
    invoice = only_invoice(app)
    upload_dir = Path(app.config["UPLOAD_DIR"])
    files = list(upload_dir.iterdir())
    assert len(files) == 1 and files[0].name == invoice.attachment_path
    assert "passwd" not in invoice.attachment_path and ".." not in invoice.attachment_path
    assert "/" not in invoice.attachment_original_name and ".." not in invoice.attachment_original_name
    assert not (Path(app.instance_path).parent / "etc").exists()


# ------------------------------------------------------------------ G9: IDOR

def test_idor_other_users_invoice_returns_404(demo_client, demo2_client, app):
    create_invoice(demo_client, attachment=(io.BytesIO(PDF_BYTES), "fatura.pdf"))
    invoice = only_invoice(app)
    for url in [f"/invoices/{invoice.id}", f"/invoices/{invoice.id}/edit", f"/invoices/{invoice.id}/attachment"]:
        assert demo2_client.get(url).status_code == 404
    assert demo2_client.post(f"/invoices/{invoice.id}/pay").status_code == 404
    assert demo2_client.post(f"/invoices/{invoice.id}/delete").status_code == 404
    assert demo2_client.post(f"/invoices/{invoice.id}/edit", data=invoice_data(amount="1")).status_code == 404
    assert only_invoice(app).status == "unpaid"
    assert "Örnek Elektrik" not in demo2_client.get("/invoices/").get_data(as_text=True)


def test_idor_other_users_transaction_returns_404(demo_client, demo2_client, app):
    with app.app_context():
        cat_id = db.session.execute(db.text("select id from categories where name='Market'")).scalar()
    demo_client.post("/transactions/new", data={
        "type": "expense", "category_id": cat_id, "amount": "120", "occurred_at": "2026-03-01T12:00",
        "merchant": "Mahalle Market", "channel": "card", "city": "Ankara"})
    with app.app_context():
        tx = Transaction.query.one()
    assert demo2_client.get(f"/transactions/{tx.id}/edit").status_code == 404
    assert demo2_client.post(f"/transactions/{tx.id}/delete").status_code == 404
    assert "Mahalle Market" not in demo2_client.get("/transactions/").get_data(as_text=True)
    with app.app_context():
        assert Transaction.query.count() == 1


# ------------------------------------------------------------------ G8: Stored XSS

XSS_PAYLOAD = '<script>alert("xss")</script><img src=x onerror=alert(1)>'


def test_stored_xss_in_notes_is_escaped(demo_client, app):
    create_invoice(demo_client, notes=XSS_PAYLOAD, provider="<b>Kötü</b> Sağlayıcı")
    invoice = only_invoice(app)
    for url in [f"/invoices/{invoice.id}", "/invoices/"]:
        html = demo_client.get(url).get_data(as_text=True)
        assert "<script>alert" not in html and "<img src=x" not in html and "<b>Kötü</b>" not in html
    html = demo_client.get(f"/invoices/{invoice.id}").get_data(as_text=True)
    assert "&lt;script&gt;alert(&#34;xss&#34;)&lt;/script&gt;" in html


def test_no_safe_filter_in_templates():
    templates = Path(__file__).resolve().parent.parent / "app" / "templates"
    for path in templates.rglob("*.html"):
        assert "|safe" not in path.read_text(encoding="utf-8").replace(" ", ""), path


# ------------------------------------------------------------------ G7: SQL injection (arama)

SQLI = ["' OR '1'='1", "%' OR 1=1 --", "'; DROP TABLE invoices;--", "\" OR \"\"=\"", "1' UNION SELECT * FROM users--"]


def test_sql_injection_in_search_boxes(demo_client, demo2_client, app):
    create_invoice(demo2_client, provider="Gizli Sağlayıcı")
    for payload in SQLI:
        for url in ["/invoices/", "/transactions/"]:
            key = "provider" if "invoices" in url else "q"
            response = demo_client.get(url, query_string={key: payload})
            assert response.status_code == 200
            assert "Gizli Sağlayıcı" not in response.get_data(as_text=True)
    with app.app_context():
        assert Invoice.query.count() == 1


def test_no_string_formatted_sql_in_code():
    import re
    root = Path(__file__).resolve().parent.parent / "app"
    pattern = re.compile(r"(execute|text)\(\s*f[\"']|(SELECT|INSERT|UPDATE|DELETE)\s.*[\"']\s*(%|\+)\s*\w", re.I)
    for path in root.rglob("*.py"):
        assert not pattern.search(path.read_text(encoding="utf-8")), path


# ------------------------------------------------------------------ İşlemler ve CSV

def test_manual_transaction_category_type_must_match(demo_client, app):
    with app.app_context():
        salary = db.session.execute(db.text("select id from categories where name='Maaş'")).scalar()
    response = demo_client.post("/transactions/new", data={
        "type": "expense", "category_id": salary, "amount": "10", "occurred_at": "2026-03-01T12:00", "channel": "card"})
    assert response.status_code == 400
    with app.app_context():
        assert Transaction.query.count() == 0


def test_csv_import_sample_template(demo_client, app):
    sample = Path(__file__).resolve().parent.parent / "app" / "static" / "ornek" / "islem_sablonu.csv"
    response = demo_client.post("/transactions/import", data={"file": (io.BytesIO(sample.read_bytes()), "s.csv")},
                                content_type="multipart/form-data")
    assert response.status_code == 302
    with app.app_context():
        assert Transaction.query.count() == 6
        assert Transaction.query.filter_by(type="income").count() == 1
        assert all(t.source == "csv" for t in Transaction.query.all())


def test_csv_import_with_bad_row_imports_nothing(demo_client, app):
    csv_text = "tarih,tur,kategori,tutar\n2026-03-01 10:00,gider,Market,100\nbozuk-tarih,gider,Market,abc\n"
    response = demo_client.post("/transactions/import", data={"file": (io.BytesIO(csv_text.encode()), "s.csv")},
                                content_type="multipart/form-data")
    assert response.status_code == 400
    assert "Satır 3" in response.get_data(as_text=True)
    with app.app_context():
        assert Transaction.query.count() == 0


def test_csv_semicolon_and_turkish_decimal(demo_client, app):
    csv_text = "tarih;tur;kategori;tutar;kanal\n15.03.2026 14:30;gider;Restoran;1.250,75;kart\n"
    demo_client.post("/transactions/import", data={"file": (io.BytesIO(csv_text.encode()), "s.csv")},
                     content_type="multipart/form-data")
    with app.app_context():
        tx = Transaction.query.one()
        assert str(tx.amount) == "1250.75" and tx.category.name == "Restoran"
