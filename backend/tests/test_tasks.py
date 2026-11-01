from app.repositories import task as task_repository
from app.repositories.task import delete_task, list_tasks, update_task_name


class RecordingCursor:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params=None):
        self.calls.append((sql, params))

    def fetchone(self):
        return None

    def fetchall(self):
        return []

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


def _patch_connection(monkeypatch):
    cursor = RecordingCursor()
    connection = RecordingConnection(cursor)
    monkeypatch.setattr(task_repository, "get_conn", lambda: connection)
    monkeypatch.setattr(task_repository, "put_conn", lambda conn: None)
    return cursor


def test_list_is_limited_to_the_caller(monkeypatch):
    cursor = _patch_connection(monkeypatch)
    list_tasks(7)
    sql, params = cursor.calls[0]
    assert "user_id" in sql
    assert params == (7,)


def test_update_and_delete_are_limited_to_the_caller(monkeypatch):
    cursor = _patch_connection(monkeypatch)
    update_task_name(5, "renamed", 7)
    delete_task(5, 7)

    update_sql, update_params = cursor.calls[0]
    delete_sql, delete_params = cursor.calls[1]
    assert "user_id" in update_sql
    assert "user_id" in delete_sql
    assert update_params == ("renamed", 5, 7)
    assert delete_params == (5, 7)
