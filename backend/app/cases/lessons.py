"""What bank officers taught us about earlier cases, and which lessons a judgement used."""

from typing import Any

from sqlalchemy import select

from app.cases.desk import Desk
from app.durable import step
from app.store.database import transaction
from app.store.models import CaseRecord, Correction

MAX_LESSONS = 20


@step
async def lessons_about(kind: str) -> list[dict[str, Any]]:
    """Officers' corrections of this kind of case, newest first. The AI picks the similar ones."""
    async with transaction() as session:
        rows = await session.execute(
            select(Correction, CaseRecord)
            .join(CaseRecord, CaseRecord.id == Correction.case_pk)
            .where(Correction.kind == kind)
            .order_by(Correction.id.desc())
            .limit(MAX_LESSONS)
        )
        return [
            {
                "number": correction.id,
                "earlier_case": case.headline,
                "our_decision": case.outcome,
                "officer_says": "right" if correction.was_right else "wrong",
                "lesson": correction.lesson,
                "officer_of": correction.bank,
            }
            for correction, case in rows
        ]


async def show_lessons(desk: Desk, offered: list[dict[str, Any]], used: list[int]) -> None:
    """Write into the audit trail which lessons changed or supported the judgement."""
    for lesson in offered:
        if lesson["number"] in used:
            await desk.note(
                "LESSON",
                f"Used what an officer of {lesson['officer_of']} taught us about an earlier case",
                reason=lesson["lesson"],
                detail=lesson,
            )
