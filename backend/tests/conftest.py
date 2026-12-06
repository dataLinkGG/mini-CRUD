import os
import tempfile

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes")
os.environ.setdefault("POSTGRES_PASSWORD", "test-password")
os.environ.setdefault("LOG_DIR", tempfile.mkdtemp(prefix="mini-crud-logs-"))

import app.repositories.database as database

database.init_pool = lambda dsn: None

import pytest

import app.main as main_module  # noqa: E402


@pytest.fixture
def app():
    main_module.app.config["PROPAGATE_EXCEPTIONS"] = False
    return main_module.app
