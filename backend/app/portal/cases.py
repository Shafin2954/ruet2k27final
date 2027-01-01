"""Cases and freezes for the portal. A bank sees only cases that concern it, and its own freezes."""

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.portal.access import ApprovedMember, BankMember
from app.privacy import hide_phones
from app.store.database import transaction
from app.store.models import (
    CallerMessage,
    CaseBank,
    CaseRecord,
    CaseStep,
    Correction,
    FreezeRecord,
    LlmCall,
    Member,
    Run,
)

router = APIRouter(prefix="/api")
MOST_ROWS = 300
HIDDEN = "Written to another bank, so the text is not shown here."
CUSTOMERS_WORDS = ("ANSWER", "READ")  # steps whose reason is what the customer told us
NO_LONGER_HOLDS = ("LAPSED", "RELEASED")


class CorrectionRequest(BaseModel):
    was_right: bool
    lesson: str = Field(min_length=5, max_length=500)


@router.get("/cases")
async def list_cases(viewer: ApprovedMember) -> list[dict[str, Any]]:
    """The newest cases first; the urgent and unsure flags come with each."""
    async with transaction() as session:
        query = select(CaseRecord, Run.run_id).join(Run, Run.id == CaseRecord.run_pk)
        if viewer.role != "ADMIN":
            query = query.join(CaseBank, CaseBank.case_pk == CaseRecord.id)
            query = query.where(CaseBank.bank == viewer.bank)
        found = (await session.execute(query.order_by(CaseRecord.id.desc()).limit(MOST_ROWS))).all()
        ids = [case.id for case, _ in found]
        costs = await _costs(session, ids)
        banks = await _banks(session, ids)
    return [
        _summary(case, run_id, banks.get(case.id, []), costs.get(case.id, 0.0))
        for case, run_id in found
    ]


@router.get("/cases/{case_pk}")
async def read_case(viewer: ApprovedMember, case_pk: int) -> dict[str, Any]:
    async with transaction() as session:
        case = await _visible_case(session, viewer, case_pk)
        run = await session.get_one(Run, case.run_pk)
        messages = list(
            await session.scalars(
                select(CallerMessage)
                .where(CallerMessage.case_pk == case_pk)
                .order_by(CallerMessage.id)
            )
        )
        message_ids = [message.message_id for message in messages]
        steps = list(
            await session.scalars(
                select(CaseStep)
                .where(
                    CaseStep.run_pk == case.run_pk,
                    (CaseStep.case_pk == case_pk)
                    | (CaseStep.case_pk.is_(None) & CaseStep.message_id.in_(message_ids)),
                )
                .order_by(CaseStep.id)
            )
        )
        freezes = list(
            await session.scalars(select(FreezeRecord).where(FreezeRecord.case_pk == case_pk))
        )
        own_customer = viewer.role == "ADMIN" or viewer.bank in {row.bank for row in messages}
        corrections = await session.scalars(
            select(Correction).where(Correction.case_pk == case_pk).order_by(Correction.id)
        )
        banks = (await _banks(session, [case_pk])).get(case_pk, [])
        cost = (await _costs(session, [case_pk])).get(case_pk, 0.0)
        return _summary(case, run.run_id, banks, cost) | {
            "message_to_caller": case.message_to_caller if own_customer else HIDDEN,
            "report_to_bank": case.report_to_bank,
            "money_map": _money_map(case, freezes, viewer),
            "messages": [_message(row, viewer) for row in messages],
            "steps": [_step(row, viewer, own_customer) for row in steps],
            "freezes": [freeze_view(row, case) for row in freezes if _may_see(viewer, row.bank)],
            "linked": await _linked(session, viewer, case),
            "corrections": [
                {
                    "id": c.id,
                    "was_right": c.was_right,
                    "lesson": c.lesson,
                    "by": c.written_by,
                    "bank": c.bank,
                }
                for c in corrections
            ],
        }


@router.post("/cases/{case_pk}/corrections")
async def correct(viewer: BankMember, case_pk: int, request: CorrectionRequest) -> dict[str, str]:
    """An officer says whether we decided well. Later judgements read the lesson."""
    async with transaction() as session:
        case = await _visible_case(session, viewer, case_pk)
        if case.status != "CLOSED":
            raise HTTPException(409, "You can review a case once it is closed")
        session.add(
            Correction(
                case_pk=case.id,
                bank=viewer.bank,
                kind=case.kind,
                was_right=request.was_right,
                lesson=hide_phones(request.lesson.strip()),
                written_by=viewer.email,
            )
        )
    return {"status": "saved"}


@router.delete("/cases/{case_pk}/corrections/{correction_id}")
async def take_back(viewer: BankMember, case_pk: int, correction_id: int) -> dict[str, str]:
    """Officers may remove their own review. Later judgements no longer read its lesson."""
    async with transaction() as session:
        await _visible_case(session, viewer, case_pk)
        correction = await session.get(Correction, correction_id)
        if correction is None or correction.case_pk != case_pk:
            raise HTTPException(404, "No such review")
        if correction.written_by != viewer.email:
            raise HTTPException(403, "Only the officer who wrote a review can take it back")
        await session.delete(correction)
    return {"status": "removed"}


@router.get("/freezes")
async def list_freezes(viewer: ApprovedMember) -> list[dict[str, Any]]:
    async with transaction() as session:
        rows = await session.execute(
            _freezes(viewer)
            .join(CaseRecord, CaseRecord.id == FreezeRecord.case_pk)
            .add_columns(CaseRecord)
            .order_by(FreezeRecord.id.desc())
            .limit(MOST_ROWS)
        )
        return [freeze_view(freeze, case) for freeze, case in rows]


def _freezes(viewer: Member):
    query = select(FreezeRecord)
    return query if viewer.role == "ADMIN" else query.where(FreezeRecord.bank == viewer.bank)


async def _visible_case(session: AsyncSession, viewer: Member, case_pk: int) -> CaseRecord:
    """The case, or the same 404 whether it doesn't exist or belongs to other banks."""
    case = await session.get(CaseRecord, case_pk)
    if case is not None and viewer.role != "ADMIN":
        if await session.get(CaseBank, (case_pk, viewer.bank)) is None:
            case = None
    if case is None:
        raise HTTPException(404, "No such case")
    return case


async def _banks(session: AsyncSession, case_pks: list[int]) -> dict[int, list[str]]:
    rows = await session.scalars(
        select(CaseBank).where(CaseBank.case_pk.in_(case_pks)).order_by(CaseBank.bank)
    )
    found: dict[int, list[str]] = {}
    for row in rows:
        found.setdefault(row.case_pk, []).append(row.bank)
    return found


async def _costs(session: AsyncSession, case_pks: list[int]) -> dict[int, float]:
    """LLM cost of each case: its own calls, and the reading of its messages before it existed."""
    own = await session.execute(
        select(LlmCall.case_pk, func.sum(LlmCall.cost_usd))
        .where(LlmCall.case_pk.in_(case_pks))
        .group_by(LlmCall.case_pk)
    )
    before = await session.execute(
        select(CallerMessage.case_pk, func.sum(LlmCall.cost_usd))
        .join(
            LlmCall,
            (LlmCall.run_pk == CallerMessage.run_pk)
            & (LlmCall.message_id == CallerMessage.message_id)
            & LlmCall.case_pk.is_(None),
        )
        .where(CallerMessage.case_pk.in_(case_pks))
        .group_by(CallerMessage.case_pk)
    )
    total: dict[int, float] = {}
    for case_pk, cost in [*own.all(), *before.all()]:
        total[case_pk] = total.get(case_pk, 0.0) + float(cost)
    return total


async def _linked(session: AsyncSession, viewer: Member, case: CaseRecord) -> list[dict[str, Any]]:
    """Other cases of the run whose money reached the same accounts, or about the same theft."""
    mine = _accounts_reached(case)
    others = await session.scalars(
        select(CaseRecord).where(CaseRecord.run_pk == case.run_pk, CaseRecord.id != case.id)
    )
    found = []
    for other in others:
        shared = mine & _accounts_reached(other)
        same_theft = _names_same_loss(case, other)
        if not shared and not same_theft:
            continue
        if viewer.role != "ADMIN":
            if await session.get(CaseBank, (other.id, viewer.bank)) is None:
                continue
        why = f"Also about {', '.join(sorted(shared))}" if shared else "Same theft"
        found.append(
            {"id": other.id, "city_case_id": other.city_case_id, "headline": other.headline}
            | {"outcome": other.outcome, "why": why}
        )
    return found


def _accounts_reached(case: CaseRecord) -> set[str]:
    """Accounts that held the money in question. A release is about the asker's own account."""
    if case.kind == "RELEASE" and case.victim_account:
        return {case.victim_account}
    return {holding["account_id"] for holding in case.money_map.get("holdings", [])}


def _names_same_loss(one: CaseRecord, other: CaseRecord) -> bool:
    if "DUPLICATE" not in (one.kind, other.kind):
        return False
    same_transfer = set(one.claim["transfers"]) & set(other.claim["transfers"])
    same_owner = one.claim["owner"] and one.claim["owner"] == other.claim["owner"]
    return bool(same_transfer or same_owner)


def _summary(case: CaseRecord, run_id: str, banks: list[str], cost: float) -> dict[str, Any]:
    return {
        "id": case.id,
        "run_id": run_id,
        "city_case_id": case.city_case_id,
        "kind": case.kind,
        "status": case.status,
        "outcome": case.outcome,
        "headline": case.headline,
        "stolen_amount": case.stolen_amount,
        "frozen_amount": case.frozen_amount,
        "urgent": case.urgent,
        "doubt": case.doubt,
        "banks": banks,
        "llm_cost_usd": round(cost, 6),
        "opened_at": case.opened_at.isoformat(),
        "closed_at": case.closed_at.isoformat() if case.closed_at else None,
    }


def _message(row: CallerMessage, viewer: Member) -> dict[str, Any]:
    allowed = viewer.role == "ADMIN" or row.bank == viewer.bank
    return {
        "id": row.message_id,
        "bank": row.bank,
        "text": row.text if allowed else HIDDEN,
        "is_owner": row.is_owner,
        "sent_at": row.sent_at,
    }


def _may_see(viewer: Member, bank: str | None) -> bool:
    return viewer.role == "ADMIN" or bank in (None, viewer.bank)


def _money_map(case: CaseRecord, freezes: list[FreezeRecord], viewer: Member) -> dict[str, Any]:
    """The whole trail and what was frozen, but what is left only to the account's bank."""
    frozen: dict[str, int] = {}
    for freeze in freezes:
        if freeze.status not in NO_LONGER_HOLDS:
            frozen[freeze.account_id] = frozen.get(freeze.account_id, 0) + freeze.amount
    holdings = [
        holding
        | {"frozen": frozen.get(holding["account_id"], 0)}
        | ({} if _may_see(viewer, holding["bank"]) else {"still_there": None})
        for holding in case.money_map.get("holdings", [])
    ]
    return case.money_map | {"holdings": holdings}


def _step(row: CaseStep, viewer: Member, own_customer: bool) -> dict[str, Any]:
    """Another bank's step without its reason, which describes that bank's customer."""
    allowed = own_customer if row.kind in CUSTOMERS_WORDS else _may_see(viewer, row.bank)
    return {
        "id": row.id,
        "kind": row.kind,
        "title": row.title,
        "reason": row.reason if allowed else None,
        "doubt": row.doubt,
        "ok": row.ok,
        "bank": row.bank,
        "documents": row.documents,
        "evidence": row.evidence,
        "city_time": row.city_time,
        "at": row.at.isoformat(),
    }


def freeze_view(row: FreezeRecord, case: CaseRecord) -> dict[str, Any]:
    return {
        "freeze_id": row.freeze_id,
        "case_id": case.id,
        "city_case_id": case.city_case_id,
        "account_id": row.account_id,
        "bank": row.bank,
        "amount": row.amount,
        "kind": row.kind,
        "status": row.status,
        "basis": row.basis,
        "updated_at": row.updated_at.isoformat(),
    }
