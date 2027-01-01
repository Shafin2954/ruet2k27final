"""The admin's view across banks: what is going on, what failed, and what the AI costs."""

from typing import Any

from fastapi import APIRouter
from sqlalchemy import func, select

from app.portal.access import Admin
from app.store.database import transaction
from app.store.models import CallerMessage, CaseRecord, CaseStep, LlmCall, Run

router = APIRouter(prefix="/api/admin")


@router.get("/overview")
async def overview(_: Admin) -> dict[str, Any]:
    async with transaction() as session:
        outcomes = await session.execute(
            select(CaseRecord.outcome, func.count()).group_by(CaseRecord.outcome)
        )
        runs = await session.scalars(select(Run).order_by(Run.id.desc()).limit(10))
        stolen, frozen = (
            await session.execute(
                select(
                    func.coalesce(func.sum(CaseRecord.stolen_amount), 0),
                    func.coalesce(func.sum(CaseRecord.frozen_amount), 0),
                ).where(CaseRecord.kind == "THEFT", CaseRecord.stolen_amount.is_not(None))
            )
        ).one()
        return {
            "messages": await session.scalar(select(func.count(CallerMessage.id))),
            "answered_without_case": await session.scalar(
                select(func.count(CallerMessage.id)).where(CallerMessage.reply.is_not(None))
            ),
            "outcomes": {outcome or "OPEN": count for outcome, count in outcomes},
            "stolen_total": stolen,
            "frozen_total": frozen,
            "failures": await session.scalar(
                select(func.count(CaseStep.id)).where(CaseStep.ok.is_(False))
            ),
            "runs": [
                {
                    "id": run.id,
                    "run_id": run.run_id,
                    "status": run.status,
                    "banks": run.connected_banks,
                    "started_at": run.created_at.isoformat(),
                }
                for run in runs
            ],
        }


@router.get("/activity")
async def activity(_: Admin, failures: bool = False, bank: str = "") -> list[dict[str, Any]]:
    """The newest steps of every case, or only what went wrong."""
    async with transaction() as session:
        query = select(CaseStep, Run.run_id).join(Run, Run.id == CaseStep.run_pk)
        if failures:
            query = query.where(CaseStep.ok.is_(False))
        if bank:
            query = query.where(CaseStep.bank == bank)
        rows = await session.execute(query.order_by(CaseStep.id.desc()).limit(200))
        return [
            {
                "id": step.id,
                "run_id": run_id,
                "case_id": step.case_pk,
                "message_id": step.message_id,
                "kind": step.kind,
                "title": step.title,
                "reason": step.reason,
                "ok": step.ok,
                "bank": step.bank,
                "city_time": step.city_time,
                "at": step.at.isoformat(),
            }
            for step, run_id in rows
        ]


@router.get("/costs")
async def costs(_: Admin) -> dict[str, Any]:
    """LLM cost in total, for each purpose and model. Each case shows its own on its page."""
    async with transaction() as session:

        async def grouped(column) -> list[dict[str, Any]]:
            rows = await session.execute(
                select(
                    column,
                    func.sum(LlmCall.cost_usd),
                    func.count(),
                    func.sum(LlmCall.input_tokens + LlmCall.output_tokens),
                    func.avg(LlmCall.seconds),
                )
                .group_by(column)
                .order_by(func.sum(LlmCall.cost_usd).desc())
            )
            return [
                {
                    "name": name,
                    "cost_usd": round(float(cost), 6),
                    "calls": calls,
                    "tokens": tokens,
                    "average_seconds": round(float(seconds), 2),
                }
                for name, cost, calls, tokens, seconds in rows
            ]

        total = await session.scalar(select(func.coalesce(func.sum(LlmCall.cost_usd), 0)))
        cases = await session.scalar(select(func.count(CaseRecord.id)))
        failed = await session.scalar(select(func.count()).where(LlmCall.ok.is_(False)))
        return {
            "total_usd": round(float(total), 6),
            "cases": cases,
            "failed_calls": failed,
            "by_purpose": await grouped(LlmCall.purpose),
            "by_model": await grouped(LlmCall.model),
        }
