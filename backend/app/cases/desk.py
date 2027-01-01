"""What a case can do in the city. Every method is a durable step: after a crash its result is read
back instead of done again. Every method also leaves a line in the audit trail.
"""

from datetime import datetime, timedelta
from typing import Any

from app.cases import files
from app.cases.files import CaseRef, RunRef
from app.city import intake
from app.city.client import CityError
from app.city.clock import city_now, parse, real_seconds
from app.city.gateway import city_for
from app.durable import step
from app.privacy import hide_phones

# Sending these twice is harmless. The others lock or move money: find out first.
HARMLESS = {"ASK_CALLER", "WATCH_ACCOUNT", "SEND_CODE", "LIST_REQUESTS"}
CLOSING_ATTEMPTS = 3


@step
async def _read(run: RunRef, path: str, params: dict[str, str]) -> dict[str, Any]:
    try:
        return hide_phones(await (await city_for(run.pk)).get(run.run_id, path, **params))
    except CityError as error:
        return {"error": error.code}


@step
async def _post(run: RunRef, path: str, body: dict[str, Any]) -> dict[str, Any]:
    try:
        return await (await city_for(run.pk)).post(run.run_id, path, body)
    except CityError as error:
        return {"error": error.code, **error.body}


@step
async def _act(case: CaseRef, key: str, body: dict[str, Any]) -> dict[str, Any]:
    """Start an action. `{"error": "BANK_TIMEOUT"}` means that it may or may not have worked."""
    earlier = await files.remember_action(case, key, body)
    if earlier and earlier["action_id"]:
        return {"action_id": earlier["action_id"], "ready_at": earlier["ready_at"]}
    if earlier and body["type"] not in HARMLESS:
        # We crashed between sending this and hearing the answer.
        return {"error": "BANK_TIMEOUT"}
    idempotency_key = f"run{case.run.pk}-{key}"
    path = f"/cases/{case.city_id}/actions"
    for attempt in (1, 2, 3):
        try:
            client = await city_for(case.run.pk)
            started = await client.post(case.run.run_id, path, body, idempotency_key)
        except CityError as error:
            if error.code == "BANK_TIMEOUT" and body["type"] in HARMLESS and attempt < 3:
                continue
            await files.update_action(case, key, status="FAILED", error=error.code)
            return {"error": error.code}
        await files.update_action(case, key, status="STARTED", **started)
        return started
    raise AssertionError("the loop above always returns")


@step
async def _wait_for_events(run: RunRef, after: int, seconds: float) -> list[dict[str, Any]]:
    return await intake.events_after(run.pk, after, seconds)


@step
async def _clock(run: RunRef) -> dict[str, Any]:
    row = await files.load_run(run.pk)
    now = city_now(row)
    return {
        "now": now.isoformat() if now else None,
        "ends_at": row.city_end,
        "seconds_per_minute": row.seconds_per_minute or 9,
        "ended": row.status == "ENDED",
        "real_minute": real_seconds(row, 1),
    }


@step
async def _download(run: RunRef, url: str) -> bytes | None:
    try:
        return await (await city_for(run.pk)).file(run.run_id, url)
    except CityError:
        return None


_write_step = step(files.write_step)
_describe = step(files.describe_case)
_save_freeze = step(files.save_freeze)
_close_file = step(files.close_file)
_messages = step(files.messages_of_case)


class Desk:
    """The tools of one workflow. Its counter gives every step a name that a replay repeats."""

    def __init__(self, run: RunRef, name: str, case: CaseRef | None = None, message_id: str = ""):
        self.run = run
        self.case = case
        self.message_id = message_id or None
        self.events_read = 0
        self._name = name
        self._count = 0

    def _key(self, what: str) -> str:
        self._count += 1
        return f"{self._name}:{self._count}:{what}"

    # --- the audit trail ---

    async def note(self, kind: str, title: str, **fields: Any) -> None:
        case_pk = self.case.pk if self.case else None
        await _write_step(
            self.run,
            self._key(kind),
            kind,
            title,
            case_pk=case_pk,
            message_id=self.message_id,
            **fields,
        )

    async def describe(self, **fields: Any) -> None:
        await _describe(self.case, **fields)

    async def messages(self) -> list[dict[str, Any]]:
        """The customer messages in this case, the first one first."""
        return await _messages(self.case)

    # --- looking things up ---

    async def transfer(self, ref: str) -> dict[str, Any] | None:
        found = await _read(self.run, f"/transfers/{ref}", {})
        return None if "error" in found else found

    async def account(self, account_id: str) -> dict[str, Any] | None:
        found = await _read(self.run, f"/accounts/{account_id}", {})
        return None if "error" in found else found

    async def book(self, account_id: str, since: str = "") -> list[dict[str, Any]]:
        params = {"from": since} if since else {}
        found = await _read(self.run, f"/accounts/{account_id}/transfers", params)
        return found.get("transfers", [])

    async def freeze(self, freeze_id: str) -> dict[str, Any] | None:
        found = await _read(self.run, f"/freezes/{freeze_id}", {})
        return None if "error" in found else found

    async def save_freeze(self, freeze: dict[str, Any], bank: str) -> None:
        await _save_freeze(self.case, freeze, bank)

    async def file(self, url: str) -> bytes | None:
        return await _download(self.run, url)

    # --- time and events ---

    async def clock(self) -> tuple[datetime, datetime, bool]:
        """City time now, when the run ends, and whether it is over."""
        clock = await _clock(self.run)
        now = parse(clock["now"])
        ends = parse(clock["ends_at"])
        return now, ends, clock["ended"] or now >= ends

    async def wait(self, city_minutes: float) -> list[dict[str, Any]]:
        """The run's new events, or an empty list when nothing happened for a while."""
        minute = (await _clock(self.run))["real_minute"]
        events = await _wait_for_events(self.run, self.events_read, city_minutes * minute)
        if events:
            self.events_read = events[-1]["n"]
        return events

    async def result_of(self, started: dict[str, Any], patience: float = 2) -> dict[str, Any]:
        """Wait for one action's result. For short workflows that do one thing at a time."""
        if "error" in started:
            return started
        deadline = parse(started["ready_at"]) + timedelta(minutes=patience)
        while True:
            for event in await self.wait(1):
                if event["kind"] == "ACTION_RESULT" and event["action_id"] == started["action_id"]:
                    return event["result"]
            now, _, over = await self.clock()
            if over or now > deadline:
                found = await _read(self.run, f"/actions/{started['action_id']}", {})
                return found.get("result") or {"error": "NO_RESULT"}

    # --- acting ---

    async def act(self, body: dict[str, Any]) -> dict[str, Any]:
        return await _act(self.case, self._key(body["type"]), body)

    async def reply(self, message_id: str, text: str) -> bool:
        sent = await _post(self.run, f"/messages/{message_id}/reply", {"message": text})
        return "error" not in sent

    async def add_message_in_city(self, message_id: str) -> bool:
        path = f"/cases/{self.case.city_id}/messages"
        sent = await _post(self.run, path, {"message_id": message_id})
        return "error" not in sent

    async def close(
        self, outcome: str, message: str, report: str, evidence: list[str], **fields: Any
    ) -> None:
        body = {
            "outcome": outcome,
            "message_to_caller": message,
            "report_to_bank": report,
            "evidence": evidence,
        }
        for _ in range(CLOSING_ATTEMPTS):
            sent = await _post(self.run, f"/cases/{self.case.city_id}/close", body)
            refused = sent.get("error")
            if refused not in ("BANK_TIMEOUT", "CITY_UNREACHABLE"):
                break
        if refused == "CASE_CLOSED":  # an earlier attempt worked
            refused = None
        await self.note(
            "CLOSE",
            f"Closed the case: {outcome}",
            ok=refused is None,
            reason=report if refused is None else f"The city refused: {refused}",
            evidence=evidence,
        )
        await _close_file(
            self.case, outcome=outcome, message_to_caller=message, report_to_bank=report, **fields
        )
