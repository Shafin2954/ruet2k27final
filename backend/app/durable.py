"""Durable work: every step is saved, and neither a passing fault nor a restart loses a case."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

from dbos import DBOS

log = logging.getLogger(__name__)
TAKE_OVER_SECONDS = 5

# A lost connection is usually back within seconds: wait 0.5, 1, 2 and 4 of them.
step = DBOS.step(retries_allowed=True, max_attempts=5, interval_seconds=0.5, backoff_rate=2)


def name_this_copy() -> str:
    """Names sort by start time, so a copy of our service can tell which others are older."""
    return f"server-{datetime.now(UTC).isoformat()}"


async def take_over_work(me: str) -> None:
    """Keep taking unfinished work from older copies of our service.

    During a restart the old copy still runs for some seconds. It can pick work up again, and
    then be switched off with it. So looking once at the start isn't enough.
    """
    while True:
        try:
            await take_over_once(me)
        except Exception as error:  # the next round tries again
            log.warning("Couldn't look for unfinished work: %s", type(error).__name__)
        await asyncio.sleep(TAKE_OVER_SECONDS)


async def take_over_once(me: str) -> None:
    unfinished = await DBOS.list_workflows_async(
        status="PENDING", load_input=False, load_output=False
    )
    older = {work.executor_id for work in unfinished if work.executor_id and work.executor_id < me}
    if older:
        await DBOS.recover_workflows_async(sorted(older))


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
