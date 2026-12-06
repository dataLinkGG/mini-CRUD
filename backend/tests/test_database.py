import pytest

import app.repositories.database as database


class RecordingConnection:
    def __init__(self, events, broken=False):
        self.events = events
        self.broken = broken

    def rollback(self):
        self.events.append("rollback")
        if self.broken:
            raise RuntimeError("rollback failed")


class RecordingPool:
    def __init__(self, events):
        self.events = events

    def putconn(self, conn):
        self.events.append("put")


def test_returned_connection_is_rolled_back_first():
    events = []
    previous = database._pool
    database._pool = RecordingPool(events)
    try:
        database.put_conn(RecordingConnection(events))
        assert events == ["rollback", "put"]
    finally:
        database._pool = previous


def test_connection_is_returned_when_rollback_fails():
    events = []
    previous = database._pool
    database._pool = RecordingPool(events)
    try:
        with pytest.raises(RuntimeError, match="rollback failed"):
            database.put_conn(RecordingConnection(events, broken=True))
        assert events == ["rollback", "put"]
    finally:
        database._pool = previous
