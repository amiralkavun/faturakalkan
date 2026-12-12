import pytest

from app import create_app


@pytest.fixture()
def app(tmp_path):
    app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False}, instance_dir=tmp_path / "instance")
    yield app


@pytest.fixture()
def client(app):
    return app.test_client()
