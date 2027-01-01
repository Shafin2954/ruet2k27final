"""The database connection, shared by the whole process."""

from sqlalchemy import Connection, inspect
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.store.models import Base

_engine: AsyncEngine | None = None
_sessions: async_sessionmaker | None = None


async def open_database(url: str) -> None:
    global _engine, _sessions
    # Supabase's free pooler takes 15 connections; the workflows need the other half.
    limits = {} if url.startswith("sqlite") else {"pool_size": 7, "max_overflow": 0}
    # hide_parameters: an error in the log must not show what a customer wrote.
    _engine = create_async_engine(url, pool_pre_ping=True, hide_parameters=True, **limits)
    async with _engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
        await connection.run_sync(_refuse_old_tables)
    _sessions = async_sessionmaker(_engine, expire_on_commit=False)


def _refuse_old_tables(connection: Connection) -> None:
    """`create_all` adds tables but never columns. Better not start than fail every message."""
    inspector = inspect(connection)
    for table in Base.metadata.sorted_tables:
        known = {column["name"] for column in inspector.get_columns(table.name)}
        missing = {column.name for column in table.columns} - known
        if missing:
            raise RuntimeError(f"The table {table.name} is outdated: it lacks {sorted(missing)}")


async def close_database() -> None:
    if _engine is not None:
        await _engine.dispose()


def transaction():
    """`async with transaction() as session:` commits at the end, or rolls back on an error."""
    if _sessions is None:
        raise RuntimeError("The database is not open yet")
    return _sessions.begin()
