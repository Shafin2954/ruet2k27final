"""Settings, read once from the environment (or the .env file at the repo root)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    city_url: str = "http://localhost:12027"
    city_key: str = ""
    database_url: str = ""
    gemini_api_key: str = ""
    openai_api_key: str = ""
    supabase_url: str = ""
    supabase_publishable_key: str = ""

    @property
    def async_database_url(self) -> str:
        """The database URL with an async driver; a local SQLite file when none is set."""
        if not self.database_url:
            return f"sqlite+aiosqlite:///{(REPO_ROOT / 'backend' / 'local.db').as_posix()}"
        for prefix in ("postgres://", "postgresql://"):
            if self.database_url.startswith(prefix):
                return "postgresql+asyncpg://" + self.database_url.removeprefix(prefix)
        return self.database_url

    @property
    def workflow_database_url(self) -> str:
        """Where DBOS keeps its workflows: the same database, through its own driver."""
        url = self.async_database_url
        if url.startswith("sqlite"):
            return url.replace("sqlite+aiosqlite", "sqlite").removesuffix(".db") + "-workflows.db"
        return url.replace("postgresql+asyncpg", "postgresql")


@lru_cache
def get_settings() -> Settings:
    return Settings()
