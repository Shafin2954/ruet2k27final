"""A passing fault must not end a case, and an old database must not start at all."""

import pytest
from sqlalchemy import text

from app.durable import crash_report
from app.store import database as store
from app.store.database import transaction


class FakeDesk:
    def __init__(self):
        self.notes = []

    async def note(self, kind, title, **fields):
        self.notes.append((kind, fields["ok"]))


async def test_the_admin_sees_a_case_that_crashed():
    desk = FakeDesk()
    with pytest.raises(ZeroDivisionError):
        async with crash_report(desk):
            raise ZeroDivisionError
    assert desk.notes == [("CRASH", False)]


async def test_an_outdated_table_stops_the_start(tmp_path):
    url = f"sqlite+aiosqlite:///{(tmp_path / 'old.db').as_posix()}"
    await store.open_database(url)
    async with store.transaction() as session:
        await session.execute(text("ALTER TABLE cases DROP COLUMN claim"))
    await store.close_database()
    with pytest.raises(RuntimeError, match="claim"):
        await store.open_database(url)
    await store.close_database()


async def test_a_database_error_does_not_show_the_data(database):  # it ends up in the logs
    with pytest.raises(Exception) as error:
        async with transaction() as session:
            await session.execute(text("INSERT INTO nowhere VALUES (:said)"), {"said": "my secret"})
    assert "my secret" not in str(error.value)
