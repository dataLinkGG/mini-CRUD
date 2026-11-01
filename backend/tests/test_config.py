import pytest

from app.config import Config


def test_missing_jwt_secret_refuses_to_start(monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "pw")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        Config.from_env()


def test_blank_database_password_refuses_to_start(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "secret")
    monkeypatch.setenv("POSTGRES_PASSWORD", "  ")
    with pytest.raises(RuntimeError, match="POSTGRES_PASSWORD"):
        Config.from_env()


def test_root_does_not_expose_environment(app):
    response = app.test_client().get("/")
    assert response.status_code == 200
    assert response.get_json() == {"service": "flask-no-orm"}
