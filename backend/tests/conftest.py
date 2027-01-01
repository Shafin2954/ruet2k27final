"""A fresh database and a fixed key for every test."""

import pytest

from app.config import get_settings
from app.store.database import close_database, open_database

KEY = "test-key"


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("CITY_KEY", KEY)
    monkeypatch.setenv("CITY_URL", "http://city.test")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{(tmp_path / 'test.db').as_posix()}")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()
    yield get_settings()
    get_settings.cache_clear()


@pytest.fixture
async def database(settings):
    await open_database(settings.async_database_url)
    yield
    await close_database()
