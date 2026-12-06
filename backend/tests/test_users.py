from app.repositories import users as users_repository
from app.repositories.users import create_user, get_user_by_email


class RecordingCursor:
    def __init__(self, row=(1, "ada@example.com", "Ada")):
        self.calls = []
        self.row = row

    def execute(self, sql, params=None):
        self.calls.append((sql, params))

    def fetchone(self):
        return self.row

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class RecordingConnection:
    def __init__(self, cursor):
        self.cursor_obj = cursor

    def cursor(self, cursor_factory=None):
        return self.cursor_obj

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def _patch_connection(monkeypatch, row=(1, "ada@example.com", "Ada")):
    cursor = RecordingCursor(row)
    connection = RecordingConnection(cursor)
    monkeypatch.setattr(users_repository, "get_conn", lambda: connection)
    monkeypatch.setattr(users_repository, "put_conn", lambda conn: None)
    return cursor


def test_create_stores_a_lowercase_email(monkeypatch):
    cursor = _patch_connection(monkeypatch)
    create_user("  Ada@Example.com ", "Ada", "hash")
    _sql, params = cursor.calls[0]
    assert params[0] == "ada@example.com"


def test_login_lookup_uses_lowercase_email(monkeypatch):
    cursor = _patch_connection(monkeypatch, row=None)
    get_user_by_email("Ada@Example.com")
    sql, params = cursor.calls[0]
    assert "lower(email)" in sql
    assert params == ("ada@example.com",)
