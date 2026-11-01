from flask_jwt_extended import create_access_token
from werkzeug.security import generate_password_hash

from app.models.users import UserRead
from app.services.users import authenticate_user


def test_login_accepts_email(app, monkeypatch):
    monkeypatch.setattr(
        "app.controllers.users.authenticate_user", lambda email, password: 4
    )
    response = app.test_client().post(
        "/api/login",
        json={"email": "ada@example.com", "password": "correct-password"},
    )
    assert response.status_code == 200
    assert "access_token" in response.get_json()


def test_login_rejects_username_field(app):
    response = app.test_client().post(
        "/api/login",
        json={"username": "ada@example.com", "password": "correct-password"},
    )
    assert response.status_code == 422


def test_authenticate_user_returns_the_id_only(monkeypatch):
    stored = generate_password_hash("correct-password")
    monkeypatch.setattr(
        "app.services.users.get_user_by_username",
        lambda email: {"id": 4, "password_hash": stored, "email": email},
    )
    assert authenticate_user("ada@example.com", "correct-password") == 4


def test_missing_user_still_checks_a_password(monkeypatch):
    checked = []

    def verify(stored_hash, password):
        checked.append(password)
        return False

    monkeypatch.setattr("app.services.users.get_user_by_username", lambda email: None)
    monkeypatch.setattr("app.services.users.verify_password", verify)
    assert authenticate_user("missing@example.com", "correct-password") is None
    assert checked == ["correct-password"]


def test_current_user_goes_through_the_service(app, monkeypatch):
    def get_user(user_id):
        return UserRead(id=user_id, email="ada@example.com", name="Ada")

    monkeypatch.setattr("app.controllers.users.Users.get", get_user)
    with app.app_context():
        token = create_access_token(identity="4")
    response = app.test_client().get(
        "/api/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.get_json()["email"] == "ada@example.com"
