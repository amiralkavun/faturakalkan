import re

import pytest

from app import create_app
from app.extensions import db
from app.models import User
from app.security.passwords import hash_password

PASSWORDS = {"admin": "Kalkan!Yonetim2026", "demo": "Fatura!Takip2026", "demo2": "Butce!Plan2026"}

TEST_CONFIG = {"TESTING": True, "WTF_CSRF_ENABLED": False, "LOGIN_MIN_RESPONSE_SECONDS": 0}


_created_apps = []


def make_app(tmp_path, **overrides):
    app = create_app({**TEST_CONFIG, **overrides}, instance_dir=tmp_path / "instance")
    _created_apps.append(app)
    return app


@pytest.fixture(autouse=True)
def _dispose_engines():
    """Her testten sonra SQLite bağlantı havuzlarını kapatır (ResourceWarning önlenir)."""
    yield
    while _created_apps:
        app = _created_apps.pop()
        with app.app_context():
            db.session.remove()
            db.engine.dispose()


@pytest.fixture()
def app(tmp_path):
    app = make_app(tmp_path)
    with app.app_context():
        for name, password in PASSWORDS.items():
            db.session.add(User(username=name, email=f"{name}@example.com", password_hash=hash_password(password),
                                role="admin" if name == "admin" else "user"))
        db.session.commit()
    yield app


@pytest.fixture()
def csrf_app(tmp_path):
    """CSRF korumasının AÇIK olduğu uygulama (gerçek davranış)."""
    app = make_app(tmp_path, WTF_CSRF_ENABLED=True)
    with app.app_context():
        db.session.add(User(username="demo", email="demo@example.com", password_hash=hash_password(PASSWORDS["demo"])))
        db.session.commit()
    yield app


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, username, password=None, ip="127.0.0.1", follow=True):
    return client.post("/login", data={"username": username, "password": password or PASSWORDS.get(username, "x")},
                       environ_base={"REMOTE_ADDR": ip}, follow_redirects=follow)


def extract_csrf(html: str) -> str:
    match = re.search(r'name="csrf_token" type="hidden" value="([^"]+)"', html) or \
        re.search(r'name="csrf_token" value="([^"]+)"', html)
    assert match, "CSRF token bulunamadı"
    return match.group(1)


@pytest.fixture()
def demo_client(app):
    c = app.test_client()
    login(c, "demo")
    return c


@pytest.fixture()
def demo2_client(app):
    c = app.test_client()
    login(c, "demo2")
    return c


@pytest.fixture()
def admin_client(app):
    c = app.test_client()
    login(c, "admin")
    return c
