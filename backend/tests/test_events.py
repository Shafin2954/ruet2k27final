"""The event API checks the key and saves the event before it answers."""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app

KEY = "test-key"


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setenv("CITY_KEY", KEY)
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{path.as_posix()}")
    get_settings.cache_clear()
    yield path
    get_settings.cache_clear()


def saved_events(path) -> int:
    with sqlite3.connect(path) as connection:
        return connection.execute("SELECT count(*) FROM inbox_events").fetchone()[0]


def test_event_with_key_is_saved(db_path):
    with TestClient(app) as client:
        response = client.post(
            "/events", json={"run_id": "R-1"}, headers={"Authorization": f"Bearer {KEY}"}
        )
    assert response.status_code == 200
    assert saved_events(db_path) == 1


@pytest.mark.parametrize("header", [{}, {"Authorization": "Bearer wrong"}])
def test_event_without_valid_key_is_rejected(db_path, header):
    with TestClient(app) as client:
        response = client.post("/events", json={"run_id": "R-1"}, headers=header)
    assert response.status_code == 401
    assert saved_events(db_path) == 0


def test_no_configured_key_rejects_everything(db_path, monkeypatch):
    monkeypatch.setenv("CITY_KEY", "")
    get_settings.cache_clear()
    with TestClient(app) as client:
        response = client.post("/events", json={}, headers={"Authorization": "Bearer "})
    assert response.status_code == 401
