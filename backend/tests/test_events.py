"""The event API checks the key, and hands every real event on exactly as it came."""

import pytest
from fastapi.testclient import TestClient

from app import events
from app.main import app
from tests.conftest import KEY

EVENT = {"run_id": "R-1", "n": 1, "kind": "BANK_JOINED", "at": "2027-01-01T22:50:00+06:00"}
GOOD_KEY = {"Authorization": f"Bearer {KEY}"}


@pytest.fixture
def handled(settings, monkeypatch):
    """What the event API handed on. The engine itself isn't started."""
    seen = []

    async def remember(payload):
        seen.append(payload)

    monkeypatch.setattr(events, "handle_event", remember)
    return seen


def test_event_with_key_is_handed_on_whole(handled):
    event = EVENT | {"bank": "NEON", "token": "abc"}
    response = TestClient(app).post("/events", json=event, headers=GOOD_KEY)
    assert response.status_code == 200
    assert handled == [event]


@pytest.mark.parametrize("header", [{}, {"Authorization": "Bearer wrong"}])
def test_event_without_valid_key_is_rejected(handled, header):
    response = TestClient(app).post("/events", json=EVENT, headers=header)
    assert response.status_code == 401
    assert handled == []


def test_no_configured_key_rejects_everything(handled, settings, monkeypatch):
    monkeypatch.setattr(settings, "city_key", "")
    response = TestClient(app).post("/events", json=EVENT, headers={"Authorization": "Bearer "})
    assert response.status_code == 401


def test_connection_check_starts_no_run(handled):
    check = EVENT | {"run_id": "R-0", "n": 0, "kind": "CONNECTION_CHECK"}
    response = TestClient(app).post("/events", json=check, headers=GOOD_KEY)
    assert response.status_code == 200
    assert handled == []
