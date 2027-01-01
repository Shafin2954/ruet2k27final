"""The database connection, shared by the whole process."""

from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.store.models import Base

_engine: AsyncEngine | None = None
_sessions: async_sessionmaker | None = None


async def open_database(url: str) -> None:
    global _engine, _sessions
    # Supabase's free pooler takes 15 connections; the workflows need the other half.
    limits = {} if url.startswith("sqlite") else {"pool_size": 7, "max_overflow": 0}
    _engine = create_async_engine(url, pool_pre_ping=True, **limits)
    async with _engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    _sessions = async_sessionmaker(_engine, expire_on_commit=False)


async def close_database() -> None:
    if _engine is not None:
        await _engine.dispose()


def transaction():
    """`async with transaction() as session:` commits at the end, or rolls back on an error."""
    if _sessions is None:
        raise RuntimeError("The database is not open yet")
    return _sessions.begin()
