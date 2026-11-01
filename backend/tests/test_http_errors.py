from psycopg2.errors import UniqueViolation


def test_invalid_user_does_not_echo_the_password(app):
    response = app.test_client().post(
        "/api/users",
        json={
            "email": "not-an-email",
            "name": "Ada",
            "password": "super-secret-password",
        },
    )
    assert response.status_code == 422
    body = response.get_json()
    assert body["error"] == "validation_error"
    assert b"super-secret-password" not in response.data


def test_login_without_a_body_is_bad_request(app):
    response = app.test_client().post("/api/login")
    assert response.status_code == 400
    assert response.get_json()["error"] == "bad_request"


def test_duplicate_email_is_conflict(app, monkeypatch):
    def already_used(*args, **kwargs):
        raise UniqueViolation()

    monkeypatch.setattr("app.services.users.create_user", already_used)
    response = app.test_client().post(
        "/api/users",
        json={
            "email": "ada@example.com",
            "name": "Ada",
            "password": "correct-password",
        },
    )
    assert response.status_code == 409
    assert response.get_json() == {
        "error": "conflict",
        "message": "Email already registered",
    }


def test_invalid_token_hides_parser_details(app):
    response = app.test_client().get(
        "/api/me",
        headers={"Authorization": "Bearer not-a-token"},
    )
    assert response.status_code == 422
    assert response.get_json() == {
        "error": "invalid_token",
        "message": "Invalid token",
    }


def test_oversized_body_is_rejected(app):
    response = app.test_client().post(
        "/api/users",
        data=b"{" + b" " * 1_100_000,
        content_type="application/json",
    )
    assert response.status_code == 413
    assert response.get_json()["error"] == "payload_too_large"
