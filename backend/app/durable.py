"""Durable steps: the result of each is saved, and a passing fault doesn't end a case."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from dbos import DBOS

# A lost connection is usually back within seconds: wait 0.5, 1, 2 and 4 of them.
step = DBOS.step(retries_allowed=True, max_attempts=5, interval_seconds=0.5, backoff_rate=2)


@asynccontextmanager
async def crash_report(desk: Any) -> AsyncIterator[None]:
    """If a case stops because of a fault of ours, the admin must see it."""
    try:
        yield
    except Exception as error:
        await desk.note(
            "CRASH",
            "We stopped working on this because of a fault in our system",
            reason=type(error).__name__,
            ok=False,
        )
        raise
