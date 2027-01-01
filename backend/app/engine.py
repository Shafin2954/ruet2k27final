"""Keeps every run going: reads its events in order, and picks it up again after a restart."""

import logging
from datetime import UTC, datetime
from typing import Any

from dbos import DBOS, SetWorkflowID
from sqlalchemy import select

from app.cases.files import RunRef
from app.cases.reception import message_workflow
from app.cases.thinking import apply_rule_change
from app.city import intake
from app.city.client import CityError
from app.city.gateway import city, city_for
from app.store.database import transaction
from app.store.models import Run

log = logging.getLogger(__name__)
LISTEN_SECONDS = 20
_started: set[int] = set()


async def handle_event(payload: dict[str, Any]) -> None:
    """Save one event from the city, and make sure that its run is being worked on."""
    run_pk, _ = await intake.save_event(city().url, payload)
    await start_run(RunRef(run_pk, payload["run_id"]))


async def start_run(run: RunRef) -> None:
    if run.pk in _started:
        return
    _started.add(run.pk)
    with SetWorkflowID(f"run-{run.pk}"):  # starting the same id again changes nothing
        await DBOS.start_workflow_async(run_workflow, run)


@DBOS.workflow()
async def run_workflow(run: RunRef) -> None:
    seen = 0
    while True:
        events = await _listen(run, seen)
        if not events and await _catch_up(run, seen):
            return
        for event in events:
            seen = event["n"]
            if event["kind"] == "BANK_JOINED":
                if not await _connect(run, event["bank"], event["token"]):
                    return
            elif event["kind"] == "RUN_STARTED":
                await _start_clock(run, event)
            elif event["kind"] == "MESSAGE":
                with SetWorkflowID(f"message-{run.pk}-{event['id']}"):
                    await DBOS.start_workflow_async(message_workflow, run, event)
            elif event["kind"] == "RULE_CHANGE":
                await apply_rule_change(run, event)
            elif event["kind"] == "RUN_ENDED":
                await _finish(run)
                return


async def resume_runs() -> None:
    """After a restart: fetch what we missed in every run that hadn't ended."""
    async with transaction() as session:
        open_runs = list(
            await session.scalars(
                select(Run).where(Run.status != "ENDED", Run.server == city().url)
            )
        )
    for row in open_runs:
        run = RunRef(row.id, row.run_id)
        try:
            await intake.catch_up(run.pk, await _inbox(run, 0))
        except (CityError, intake.OtherRun) as error:
            log.warning("Run %s can't go on: %s", run.run_id, error)
            if not isinstance(error, CityError) or error.code == "RUN_NOT_FOUND":
                await _mark_ended(run.pk)
                continue
        await start_run(run)


@DBOS.step()
async def _listen(run: RunRef, after: int) -> list[dict[str, Any]]:
    return await intake.events_after(run.pk, after, LISTEN_SECONDS)


@DBOS.step()
async def _catch_up(run: RunRef, after: int) -> bool:
    """Nothing came for a while: ask the city if we missed something. True if the run is gone."""
    async with transaction() as session:
        if (await session.get_one(Run, run.pk)).status == "ENDED":
            return True
    try:
        await intake.fill_gaps(run.pk, await _inbox(run, after))
    except CityError as error:
        log.warning("Couldn't read the inbox of %s: %s", run.run_id, error.code)
    return False


async def _inbox(run: RunRef, after: int) -> list[dict[str, Any]]:
    return (await city().get(run.run_id, "/inbox", after=after))["events"]


@DBOS.step()
async def _connect(run: RunRef, bank: str, token: str) -> bool:
    """Send the bank's token back. False if this is a late event of a run that is over."""
    client = await city_for(run.pk)
    try:
        await client.post(run.run_id, f"/banks/{bank}/connect", {"token": token})
    except CityError as error:
        if error.code not in ("RUN_FINISHED", "RUN_NOT_FOUND"):
            raise
        await _mark_ended(run.pk)
        return False
    async with transaction() as session:
        row = await session.get_one(Run, run.pk)
        row.connected_banks = sorted({*row.connected_banks, bank})
    return True


@DBOS.step()
async def _start_clock(run: RunRef, event: dict[str, Any]) -> None:
    received = await intake.received_at(run.pk, event["n"])
    async with transaction() as session:
        row = await session.get_one(Run, run.pk)
        row.status = "RUNNING"
        row.city_start, row.city_end = event["starts_at"], event["ends_at"]
        row.seconds_per_minute = event["seconds_per_minute"]
        row.clock_started_at = received or datetime.now(UTC)


@DBOS.step()
async def _finish(run: RunRef) -> None:
    await _mark_ended(run.pk)


async def _mark_ended(run_pk: int) -> None:
    async with transaction() as session:
        (await session.get_one(Run, run_pk)).status = "ENDED"
    await intake.announce(run_pk)
