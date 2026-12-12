"""Bölüm 5 güvenlik gereksinimleri: G1–G6, G12–G14."""
import json
import sqlite3
import time
from datetime import timedelta

import pyotp

from app.extensions import db
from app.models import Alert, AuditLog, BlockedIP, LoginAttempt, User, now
from app.security.audit import verify_chain
from app.security.crypto import decrypt_str
from app.security.passwords import is_common_password, validate_password

from .conftest import PASSWORDS, extract_csrf, login


# ------------------------------------------------------------------ G1: Parola saklama ve politika

def test_password_stored_as_argon2id_not_plaintext(app):
    with app.app_context():
        user = User.query.filter_by(username="demo").one()
        assert user.password_hash.startswith("$argon2id$")
        assert PASSWORDS["demo"] not in user.password_hash
    raw = sqlite3.connect(app.config["SQLALCHEMY_DATABASE_URI"].replace("sqlite:///", ""))
    dump = "\n".join(raw.iterdump())
    raw.close()
    assert PASSWORDS["demo"] not in dump


def test_password_policy_rejects_weak_passwords():
    assert validate_password("kisa1A")                    # kısa
    assert validate_password("tamamenkucuk123")           # büyük harf yok
    assert validate_password("TAMAMENBUYUK123")           # küçük harf yok
    assert validate_password("RakamYokParola")            # rakam yok
    assert validate_password("Password2026!")             # yaygın parola kökü
    assert validate_password("Qwertyuiop1")               # yaygın parola kökü
    assert validate_password("Ahmet12345X", username="ahmet")  # kullanıcı adını içeriyor
    assert validate_password("Guclu-Fatura-2026") == []
    assert is_common_password("password")


def test_register_rejects_weak_password_and_accepts_strong(client):
    response = client.post("/register", data={"username": "yeni", "email": "yeni@example.com",
                                              "password": "password123", "confirm": "password123"})
    assert response.status_code == 200
    assert "büyük harf" in response.get_data(as_text=True)
    response = client.post("/register", data={"username": "yeni", "email": "yeni@example.com",
                                              "password": "Guclu-Fatura-2026", "confirm": "Guclu-Fatura-2026"})
    assert response.status_code == 302
    with client.application.app_context():
        assert User.query.filter_by(username="yeni").one().password_hash.startswith("$argon2id$")


# ------------------------------------------------------------------ G2: Brute-force

def test_account_locked_after_five_failures_even_with_correct_password(client, app):
    for _ in range(5):
        response = login(client, "demo", "YanlisParola1")
        assert "Kullanıcı adı veya parola hatalı." in response.get_data(as_text=True)
    with app.app_context():
        user = User.query.filter_by(username="demo").one()
        assert user.is_locked
        assert Alert.query.filter_by(alert_type="brute_force", user_id=user.id).count() == 1
    response = login(client, "demo", PASSWORDS["demo"])
    body = response.get_data(as_text=True)
    assert "Kullanıcı adı veya parola hatalı." in body   # kilit bilgisi sızdırılmıyor
    assert "kilit" not in body.lower()


def test_unknown_and_wrong_password_give_same_message(client):
    a = login(client, "olmayan_kullanici", "Herhangi1Parola").get_data(as_text=True)
    b = login(client, "demo", "Herhangi1Parola").get_data(as_text=True)
    assert "Kullanıcı adı veya parola hatalı." in a and "Kullanıcı adı veya parola hatalı." in b


def test_constant_response_time(tmp_path):
    from .conftest import make_app
    app = make_app(tmp_path, LOGIN_MIN_RESPONSE_SECONDS=0.3)
    c = app.test_client()
    started = time.perf_counter()
    login(c, "kimse_yok", "Parola12345")
    assert time.perf_counter() - started >= 0.3


def test_distributed_brute_force_locks_account(client, app):
    for i in range(5):
        login(client, "demo", "YanlisParola1", ip=f"10.0.0.{i + 1}")
    with app.app_context():
        user = User.query.filter_by(username="demo").one()
        assert user.is_locked
        alert = Alert.query.filter_by(alert_type="brute_force").one()
        assert "5 farklı IP" in alert.reasons


def test_successful_login_resets_counter(client, app):
    for _ in range(4):
        login(client, "demo", "YanlisParola1")
    login(client, "demo")
    with app.app_context():
        assert User.query.filter_by(username="demo").one().failed_login_count == 0


# ------------------------------------------------------------------ G3: Password spraying

def test_password_spraying_blocks_ip(client, app):
    ip = "203.0.113.7"
    for name in ["ali", "ayse", "mehmet", "fatma", "demo"]:
        login(client, name, "Sifre12345", ip=ip)
    with app.app_context():
        assert db.session.get(BlockedIP, ip) is not None
        assert Alert.query.filter_by(alert_type="password_spraying").count() == 1
    # Engelli IP doğru parolayla bile giremez; başka IP girebilir
    assert login(client, "demo", ip=ip, follow=False).status_code == 429
    assert login(client, "demo", ip="198.51.100.1", follow=False).status_code == 302


# ------------------------------------------------------------------ G4: 2FA ve yeni konum

def test_totp_setup_and_login(client, app):
    login(client, "demo")
    client.post("/security/2fa/setup")
    with app.app_context():
        user = User.query.filter_by(username="demo").one()
        secret = decrypt_str(user.totp_secret_encrypted)
        assert secret and secret not in user.totp_secret_encrypted  # şifreli saklanıyor (G11)
    assert client.post("/security/2fa/enable", data={"code": "000000"}).status_code == 400
    client.post("/security/2fa/enable", data={"code": pyotp.TOTP(secret).now()})
    with app.app_context():
        assert User.query.filter_by(username="demo").one().totp_enabled

    fresh = app.test_client()
    response = login(fresh, "demo", follow=False)
    assert response.headers["Location"].endswith("/login/2fa")
    assert fresh.get("/").status_code == 302          # kod girilmeden giriş yok
    response = fresh.post("/login/2fa", data={"code": "123456"})
    assert "Doğrulama kodu hatalı." in response.get_data(as_text=True)
    response = fresh.post("/login/2fa", data={"code": pyotp.TOTP(secret).now()})
    assert response.status_code == 302
    assert fresh.get("/").status_code == 200


def test_new_login_location_alert(client, app):
    login(client, "demo", ip="127.0.0.1")
    other = app.test_client()
    login(other, "demo", ip="192.0.2.50")
    with app.app_context():
        assert Alert.query.filter_by(alert_type="new_login_location").count() == 1


# ------------------------------------------------------------------ G5: Oturum güvenliği

def test_session_cookie_flags(client):
    response = login(client, "demo", follow=False)
    cookie = response.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie


def test_session_regenerated_on_login(client):
    client.get("/login")
    with client.session_transaction() as sess:
        sess["saldirgan_verisi"] = "sabitlenmis-oturum"
    login(client, "demo")
    with client.session_transaction() as sess:
        assert "saldirgan_verisi" not in sess
        assert "_user_id" in sess


def test_idle_timeout_logs_out(client):
    login(client, "demo")
    assert client.get("/").status_code == 200
    with client.session_transaction() as sess:
        sess["last_seen"] = time.time() - 31 * 60
    response = client.get("/")
    assert response.status_code == 302 and "/login" in response.headers["Location"]
    assert client.get("/").status_code == 302


# ------------------------------------------------------------------ G6: CSRF

def test_post_without_csrf_token_rejected(csrf_app):
    c = csrf_app.test_client()
    response = c.post("/login", data={"username": "demo", "password": PASSWORDS["demo"]})
    assert response.status_code == 400
    response = c.post("/login", data={"username": "demo", "password": PASSWORDS["demo"], "csrf_token": "sahte"})
    assert response.status_code == 400


def test_post_with_csrf_token_accepted_and_logout_requires_token(csrf_app):
    c = csrf_app.test_client()
    token = extract_csrf(c.get("/login").get_data(as_text=True))
    response = c.post("/login", data={"username": "demo", "password": PASSWORDS["demo"], "csrf_token": token})
    assert response.status_code == 302
    assert c.post("/logout").status_code == 400          # token'sız çıkış reddedilir
    assert c.get("/logout").status_code == 405           # durum değiştiren işlem GET ile yapılamaz


# ------------------------------------------------------------------ G7: SQL injection (giriş formu)

SQLI_PAYLOADS = ["' OR '1'='1", "admin'--", "' OR 1=1--", "'; DROP TABLE users;--", "\" OR \"\"=\""]


def test_sql_injection_in_login_has_no_effect(client, app):
    for payload in SQLI_PAYLOADS:
        response = login(client, payload, payload)
        assert response.status_code == 200
        assert "Kullanıcı adı veya parola hatalı." in response.get_data(as_text=True)
    with app.app_context():
        assert User.query.count() == 3   # tablo duruyor


# ------------------------------------------------------------------ G9, G14: Yetkilendirme

def test_non_admin_gets_403_on_admin_pages(demo_client):
    for url in ["/admin/users", "/admin/security", "/admin/audit"]:
        assert demo_client.get(url).status_code == 403
    assert demo_client.post("/admin/users/2/role", data={"role": "admin"}).status_code == 403


def test_anonymous_redirected_to_login(client):
    response = client.get("/admin/users")
    assert response.status_code == 302 and "/login" in response.headers["Location"]


def test_admin_can_change_role_but_not_own(admin_client, app):
    with app.app_context():
        admin_id = User.query.filter_by(username="admin").one().id
        demo_id = User.query.filter_by(username="demo").one().id
    admin_client.post(f"/admin/users/{demo_id}/role", data={"role": "admin"})
    admin_client.post(f"/admin/users/{admin_id}/role", data={"role": "user"})
    with app.app_context():
        assert db.session.get(User, demo_id).role == "admin"
        assert db.session.get(User, admin_id).role == "admin"
        assert AuditLog.query.filter_by(action="role_changed").count() == 1


def test_admin_unlocks_locked_user(admin_client, app):
    with app.app_context():
        user = User.query.filter_by(username="demo").one()
        user.locked_until = now() + timedelta(minutes=10)
        user.failed_login_count = 5
        db.session.commit()
        user_id = user.id
    admin_client.post(f"/admin/users/{user_id}/unlock")
    with app.app_context():
        assert not db.session.get(User, user_id).is_locked


# ------------------------------------------------------------------ G12: Güvenlik başlıkları

def test_security_headers_present_on_every_response(client):
    for url in ["/login", "/register", "/olmayan-sayfa"]:
        headers = client.get(url).headers
        assert "default-src 'self'" in headers["Content-Security-Policy"]
        assert "script-src 'self'" in headers["Content-Security-Policy"]
        assert headers["X-Frame-Options"] == "DENY"
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert headers["Referrer-Policy"] == "same-origin"


def test_no_inline_scripts_in_pages(demo_client):
    html = demo_client.get("/security").get_data(as_text=True)
    import re
    for tag in re.findall(r"<script[^>]*>", html):
        assert "src=" in tag or 'type="application/json"' in tag


def test_error_pages_hide_internals(app):
    app.config["PROPAGATE_EXCEPTIONS"] = False

    @app.route("/patlat")
    def patlat():
        raise RuntimeError("gizli-ic-detay")

    response = app.test_client().get("/patlat")
    assert response.status_code == 500
    body = response.get_data(as_text=True)
    assert "gizli-ic-detay" not in body and "Traceback" not in body
    assert not app.debug


# ------------------------------------------------------------------ G13: Denetim kaydı

def test_audit_chain_detects_tampering(client, app):
    login(client, "demo")
    login(app.test_client(), "demo", "YanlisParola1")
    login(app.test_client(), "admin")
    with app.app_context():
        assert verify_chain().ok
        entries = AuditLog.query.order_by(AuditLog.id).all()
        assert len(entries) >= 3
        target = entries[1]
        target.details = json.dumps({"username": "degistirildi"})
        db.session.commit()
        result = verify_chain()
        assert not result.ok and result.first_broken_id == target.id


def test_audit_chain_detects_deletion(client, app):
    for _ in range(3):
        login(app.test_client(), "demo")
    with app.app_context():
        entries = AuditLog.query.order_by(AuditLog.id).all()
        db.session.delete(entries[1])
        db.session.commit()
        result = verify_chain()
        assert not result.ok and result.first_broken_id == entries[2].id


def test_audit_log_never_contains_passwords(client, app):
    login(client, "demo", "GizliYanlis99X")
    login(client, "demo")
    with app.app_context():
        dump = " ".join(e.details for e in AuditLog.query.all())
        assert "GizliYanlis99X" not in dump and PASSWORDS["demo"] not in dump


def test_admin_verify_button(admin_client):
    response = admin_client.post("/admin/audit/verify", follow_redirects=True)
    assert "zincir sağlam" in response.get_data(as_text=True)


def test_login_attempts_recorded(client, app):
    login(client, "demo", "YanlisParola1", ip="10.1.1.1")
    with app.app_context():
        attempt = LoginAttempt.query.filter_by(ip_address="10.1.1.1").one()
        assert not attempt.success and attempt.failure_reason == "bad_password"
