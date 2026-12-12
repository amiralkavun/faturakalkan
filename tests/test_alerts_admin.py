"""Uyarı sayfası ve geri bildirim, admin sayfaları, demo verisi."""
import json

from app.extensions import db
from app.models import Alert, AuditLog, Transaction, User
from app.security.passwords import validate_password

from .conftest import login, make_app


def _alert_for(app, username="demo", **kwargs):
    with app.app_context():
        user = User.query.filter_by(username=username).one()
        alert = Alert(user_id=user.id, alert_type="suspicious_transaction", severity="high", title="Test uyarısı",
                      reasons=json.dumps({"rules": ["Gece saatinde farklı şehirde işlem."], "model_probability": 0.93,
                                          "threshold": 0.54, "top_features": [{"label": "Saat", "value": 3}]}),
                      **kwargs)
        db.session.add(alert)
        db.session.commit()
        return alert.id


def test_alert_list_and_detail_show_reasons(demo_client, app):
    alert_id = _alert_for(app)
    assert "Test uyarısı" in demo_client.get("/alerts/").get_data(as_text=True)
    html = demo_client.get(f"/alerts/{alert_id}").get_data(as_text=True)
    assert "Gece saatinde farklı şehirde işlem." in html and "%93" in html and "Bu işlemi ben yaptım" in html


def test_alert_feedback_false_positive_and_confirmed(demo_client, app):
    alert_id = _alert_for(app)
    demo_client.post(f"/alerts/{alert_id}/feedback", data={"value": "false_positive"})
    with app.app_context():
        assert db.session.get(Alert, alert_id).status == "false_positive"
        assert AuditLog.query.filter_by(action="alert_feedback").count() == 1
    demo_client.post(f"/alerts/{alert_id}/feedback", data={"value": "confirmed_fraud"})
    with app.app_context():
        assert db.session.get(Alert, alert_id).status == "confirmed_fraud"
    assert demo_client.post(f"/alerts/{alert_id}/feedback", data={"value": "hack"}).status_code == 400


def test_alert_idor(demo2_client, app):
    alert_id = _alert_for(app, "demo")
    assert demo2_client.get(f"/alerts/{alert_id}").status_code == 404
    assert demo2_client.post(f"/alerts/{alert_id}/feedback", data={"value": "false_positive"}).status_code == 404
    with app.app_context():
        assert db.session.get(Alert, alert_id).status == "open"


def test_admin_pages_render(admin_client, app):
    login(app.test_client(), "demo", "YanlisParola1", ip="10.9.9.9")
    for url in ["/admin/users", "/admin/security", "/admin/audit", "/admin/model"]:
        response = admin_client.get(url)
        assert response.status_code == 200, url
    assert "10.9.9.9" in admin_client.get("/admin/security").get_data(as_text=True)
    model_page = admin_client.get("/admin/model").get_data(as_text=True)
    assert "Random Forest" in model_page and "Hibrit" in model_page
    assert admin_client.get("/admin/model/figures/roc_curves.png").status_code == 200
    assert admin_client.get("/admin/model/figures/..%2F..%2Fapp%2Fconfig.py").status_code == 404


def test_admin_unblock_ip(admin_client, app):
    attacker = app.test_client()
    for name in ["a1", "a2", "a3", "a4", "a5"]:
        login(attacker, name, "Sifre12345", ip="198.51.100.66")
    assert login(attacker, "demo", ip="198.51.100.66", follow=False).status_code == 429
    admin_client.post("/admin/blocked-ips/198.51.100.66/unblock")
    assert login(attacker, "demo", ip="198.51.100.66", follow=False).status_code == 302


def test_demo_seed(tmp_path):
    from scripts.demo_verisi import ACCOUNTS, seed
    for username, _, password, _ in ACCOUNTS:
        assert validate_password(password, username) == []
    app = make_app(tmp_path)
    assert seed(app) is True
    assert seed(app) is False          # ikinci çalıştırma hiçbir şey eklemez
    with app.app_context():
        demo = User.query.filter_by(username="demo").one()
        assert User.query.filter_by(username="admin").one().role == "admin"
        assert Transaction.query.filter_by(user_id=demo.id).count() > 500
        assert Alert.query.filter_by(user_id=demo.id, status="open").count() >= 3
        assert Alert.query.filter_by(user_id=demo.id, alert_type="abnormal_invoice").count() >= 1
    client = app.test_client()
    login(client, "demo", "Fatura!Takip2026")
    for url in ["/", "/invoices/", "/transactions/", "/analysis", "/reports", "/alerts/", "/security"]:
        assert client.get(url).status_code == 200, url
    assert "Gecikmiş" in client.get("/").get_data(as_text=True)
