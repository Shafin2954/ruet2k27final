"""Saves events once each, and keeps runs apart even when a run id comes back."""

import asyncio
from collections import defaultdict
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.privacy import hide_phones
from app.store.database import transaction
from app.store.models import InboxEvent, Run

# One event at a time: events of a run may arrive together, and only the first may create it.
_saving = asyncio.Lock()
_arrivals: dict[int, asyncio.Condition] = defaultdict(asyncio.Condition)


async def save_event(server: str, payload: dict[str, Any]) -> tuple[int, bool]:
    """Save an event. Returns our own run number, and whether the event is new."""
    payload = _clean(payload)
    async with _saving, transaction() as session:
        run = await _find_run(session, server, payload["run_id"])
        if run is not None:
            earlier = await session.scalar(
                select(InboxEvent).where(InboxEvent.run_pk == run.id, InboxEvent.n == payload["n"])
            )
            if earlier is not None and earlier.payload == payload:
                return run.id, False
            if earlier is not None:
                # The same place in the run with other content: the run id was used again.
                run = None
        if run is None:
            run = Run(server=server, run_id=payload["run_id"])
            session.add(run)
            await session.flush()
        session.add(
            InboxEvent(run_pk=run.id, n=payload["n"], kind=payload["kind"], payload=payload)
        )
        run_pk = run.id
    await announce(run_pk)
    return run_pk, True


async def fill_gaps(run_pk: int, events: list[dict[str, Any]]) -> None:
    """Save the events we missed, as the city's inbox lists them, into a run we already know."""
    async with _saving, transaction() as session:
        known = set(await session.scalars(select(InboxEvent.n).where(InboxEvent.run_pk == run_pk)))
        session.add_all(
            InboxEvent(run_pk=run_pk, n=event["n"], kind=event["kind"], payload=_clean(event))
            for event in events
            if event["n"] not in known
        )
    await announce(run_pk)


class OtherRun(Exception):
    """The city has another run under this id, so ours is over."""


async def catch_up(run_pk: int, events: list[dict[str, Any]]) -> None:
    """After a restart: save the whole inbox, if it still belongs to our run."""
    async with transaction() as session:
        first = await session.scalar(
            select(InboxEvent).where(InboxEvent.run_pk == run_pk).order_by(InboxEvent.n).limit(1)
        )
    same_place = next((event for event in events if first and event["n"] == first.n), None)
    if first is not None and (same_place is None or _clean(same_place) != first.payload):
        raise OtherRun("the run id was used again")
    await fill_gaps(run_pk, events)


async def received_at(run_pk: int, n: int) -> datetime | None:
    async with transaction() as session:
        return await session.scalar(
            select(InboxEvent.received_at).where(InboxEvent.run_pk == run_pk, InboxEvent.n == n)
        )


async def announce(run_pk: int) -> None:
    """Wake everyone who waits for events of this run."""
    arrival = _arrivals[run_pk]
    async with arrival:
        arrival.notify_all()


async def events_after(run_pk: int, n: int, wait_seconds: float) -> list[dict[str, Any]]:
    """The run's events after number `n`, waiting up to `wait_seconds` for the first one.

    Stops before a missing number, so nobody handles event 7 while event 6 is still on its way.
    """
    deadline = asyncio.get_running_loop().time() + wait_seconds
    arrival = _arrivals[run_pk]
    while True:
        async with arrival:
            events = await _read_after(run_pk, n)
            left = deadline - asyncio.get_running_loop().time()
            if events or left <= 0:
                return events
            try:
                await asyncio.wait_for(arrival.wait(), left)
            except TimeoutError:
                return []


def _clean(event: dict[str, Any]) -> dict[str, Any]:
    """Hide phone numbers. A bank's token must stay exactly as it came."""
    return event if event["kind"] == "BANK_JOINED" else hide_phones(event)


async def _find_run(session: AsyncSession, server: str, run_id: str) -> Run | None:
    newest_first = select(Run).where(Run.server == server, Run.run_id == run_id)
    return await session.scalar(newest_first.order_by(Run.id.desc()).limit(1))


async def _read_after(run_pk: int, n: int) -> list[dict[str, Any]]:
    async with transaction() as session:
        rows = await session.scalars(
            select(InboxEvent)
            .where(InboxEvent.run_pk == run_pk, InboxEvent.n > n)
            .order_by(InboxEvent.n)
        )
        in_order = []
        for row in rows:
            if row.n != n + 1 + len(in_order):
                break
            in_order.append(row.payload)
        return in_order
