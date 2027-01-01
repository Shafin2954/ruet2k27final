"""Our own case files in the database: open, join, describe and close."""

import asyncio
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select, update

from app.city.clock import city_now
from app.privacy import hide_phones
from app.store.database import transaction
from app.store.models import (
    ActionRecord,
    CallerMessage,
    CaseBank,
    CaseRecord,
    CaseStep,
    Correction,
    FreezeRecord,
    Run,
    utc_now,
)

# Two messages about one theft can arrive together: only one may open the case.
opening = asyncio.Lock()
MAX_LESSONS = 5


@dataclass(frozen=True)
class RunRef:
    pk: int
    run_id: str


@dataclass(frozen=True)
class CaseRef:
    run: RunRef
    pk: int
    city_id: str


async def load_run(run_pk: int) -> Run:
    async with transaction() as session:
        return await session.get_one(Run, run_pk)


async def save_message(run: RunRef, event: dict[str, Any], reading: dict[str, Any]) -> None:
    async with transaction() as session:
        row = await _message(session, run, event["id"])
        if row is None:
            row = CallerMessage(run_pk=run.pk, message_id=event["id"])
            session.add(row)
        row.bank = event["bank"]
        row.customer_id = event["customer"]["id"]
        row.text = event["text"]
        row.accounts = event["customer"]["accounts"]
        row.attachments = event["attachments"]
        row.sent_at = event["at"]
        row.is_owner = not reading["about_someone_elses_account"]
        row.reading = hide_phones(reading)


async def save_reply(run: RunRef, message_id: str, reply: str) -> None:
    async with transaction() as session:
        row = await _message(session, run, message_id)
        row.reply = reply


async def case_of_message(run: RunRef, message_id: str) -> CaseRef | None:
    async with transaction() as session:
        row = await _message(session, run, message_id)
        if row is None or row.case_pk is None:
            return None
        case = await session.get_one(CaseRecord, row.case_pk)
        return CaseRef(run, case.id, case.city_case_id)


async def find_same_theft(
    run: RunRef, event: dict[str, Any], reading: dict[str, Any]
) -> CaseRef | None:
    """An open theft case about the same payment, or about the same person's loss."""
    about_other = reading["about_someone_elses_account"]
    owner = reading["owner_name"] if about_other else event["customer"]["name"]
    accounts = set(reading["account_ids"] if about_other else event["customer"]["accounts"])
    transfers = set(reading["transfer_ids"])
    async with transaction() as session:
        cases = await session.scalars(
            select(CaseRecord).where(
                CaseRecord.run_pk == run.pk,
                CaseRecord.kind == "THEFT",
                CaseRecord.status == "OPEN",
            )
        )
        for case in cases:
            claim = case.claim
            known = {*claim["transfers"], *(hop["ref"] for hop in case.money_map.get("hops", []))}
            same_victim = bool(accounts & set(claim["accounts"])) or _same(owner, claim["owner"])
            amounts = {claim["amount"], case.stolen_amount} - {None}
            same_amount = not amounts or not reading["amount"] or reading["amount"] in amounts
            both_named = transfers and known
            if transfers & known or (same_victim and same_amount and not both_named):
                return CaseRef(run, case.id, case.city_case_id)
    return None


def _same(name: str | None, other: str | None) -> bool:
    return bool(name and other) and name.casefold().split() == other.casefold().split()


async def create_case(run: RunRef, city_id: str, message_id: str, **fields: Any) -> CaseRef:
    banks = fields.pop("banks")
    async with transaction() as session:
        case = CaseRecord(run_pk=run.pk, city_case_id=city_id, **fields)
        session.add(case)
        await session.flush()
        session.add_all(CaseBank(case_pk=case.id, bank=bank) for bank in sorted(banks))
        await _put_message_in_case(session, run, message_id, case.id)
        return CaseRef(run, case.id, city_id)


async def messages_of_case(case: CaseRef) -> list[dict[str, Any]]:
    """The messages in a case, the first one first, as plain data."""
    async with transaction() as session:
        rows = await session.scalars(
            select(CallerMessage).where(CallerMessage.case_pk == case.pk).order_by(CallerMessage.id)
        )
        return [
            {
                "id": row.message_id,
                "bank": row.bank,
                "text": row.text,
                "at": row.sent_at,
                "accounts": row.accounts,
                "attachments": row.attachments,
                "is_owner": row.is_owner,
                "reading": row.reading,
            }
            for row in rows
        ]


async def latest_corrections(kind: str) -> list[str]:
    """What officers taught us about this kind of case, newest first."""
    async with transaction() as session:
        rows = await session.scalars(
            select(Correction)
            .where(Correction.kind == kind)
            .order_by(Correction.id.desc())
            .limit(MAX_LESSONS)
        )
        return [f"Our decision was {'right' if r.was_right else 'wrong'}: {r.lesson}" for r in rows]


async def add_message(case: CaseRef, message_id: str) -> None:
    async with transaction() as session:
        await _put_message_in_case(session, case.run, message_id, case.pk)


async def describe_case(case: CaseRef, banks: set[str] = frozenset(), **fields: Any) -> None:
    async with transaction() as session:
        row = await session.get_one(CaseRecord, case.pk)
        for name, value in fields.items():
            setattr(row, name, value)
        for bank in banks:
            await session.merge(CaseBank(case_pk=case.pk, bank=bank))


async def close_file(case: CaseRef, **fields: Any) -> None:
    await describe_case(case, status="CLOSED", closed_at=utc_now(), **fields)


async def write_step(run: RunRef, key: str, kind: str, title: str, **fields: Any) -> None:
    """Add a line to the audit trail, once for each key."""
    async with transaction() as session:
        already = await session.scalar(
            select(CaseStep.id).where(CaseStep.run_pk == run.pk, CaseStep.key == key)
        )
        if already is not None:
            return
        now = city_now(await session.get_one(Run, run.pk))
        session.add(
            CaseStep(
                run_pk=run.pk,
                key=key,
                kind=kind,
                title=hide_phones(title),
                city_time=now.isoformat() if now else None,
                **hide_phones(fields),
            )
        )


async def save_freeze(case: CaseRef, freeze: dict[str, Any], bank: str) -> None:
    async with transaction() as session:
        row = await session.scalar(
            select(FreezeRecord).where(
                FreezeRecord.run_pk == case.run.pk, FreezeRecord.freeze_id == freeze["freeze_id"]
            )
        )
        if row is None:
            row = FreezeRecord(
                run_pk=case.run.pk, case_pk=case.pk, freeze_id=freeze["freeze_id"], bank=bank
            )
            session.add(row)
        for name in ("account_id", "amount", "kind", "status", "basis"):
            setattr(row, name, freeze[name])


async def freeze_owner(run: RunRef, freeze_id: str) -> int | None:
    """Our case that made a freeze, if it was ours."""
    async with transaction() as session:
        return await session.scalar(
            select(FreezeRecord.case_pk).where(
                FreezeRecord.run_pk == run.pk, FreezeRecord.freeze_id == freeze_id
            )
        )


async def remember_action(case: CaseRef, key: str, body: dict[str, Any]) -> dict[str, Any] | None:
    """Save an action before sending it. Returns the earlier attempt if this key was used."""
    async with transaction() as session:
        row = await session.scalar(
            select(ActionRecord).where(ActionRecord.run_pk == case.run.pk, ActionRecord.key == key)
        )
        if row is not None:
            return {"status": row.status, "action_id": row.action_id, "ready_at": row.ready_at}
        session.add(ActionRecord(run_pk=case.run.pk, case_pk=case.pk, key=key, body=body))
    return None


async def update_action(case: CaseRef, key: str, **fields: Any) -> None:
    async with transaction() as session:
        await session.execute(
            update(ActionRecord)
            .where(ActionRecord.run_pk == case.run.pk, ActionRecord.key == key)
            .values(**fields)
        )


async def _message(session, run: RunRef, message_id: str) -> CallerMessage | None:
    return await session.scalar(
        select(CallerMessage).where(
            CallerMessage.run_pk == run.pk, CallerMessage.message_id == message_id
        )
    )


async def _put_message_in_case(session, run: RunRef, message_id: str, case_pk: int) -> None:
    row = await _message(session, run, message_id)
    row.case_pk = case_pk
