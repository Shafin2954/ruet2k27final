"""Closes a case: one message to the caller and one report to the bank."""

from typing import Any

from app.cases import thinking
from app.cases.desk import Desk

ONLY_RECEIVED = """At least one reader doesn't own the account. In message_to_caller say only that
the report was received and what they can do next. Give no amounts, results, names or transfers."""


async def close_case(
    desk: Desk, outcome: str, facts: dict[str, Any], evidence: list[str], **fields: Any
) -> None:
    facts = {"outcome": outcome, **facts}
    if not facts.get("every_writer_owns_the_account", True):
        facts["privacy_rule"] = ONLY_RECEIVED
    why = thinking.purpose("write closing", desk.run, desk.case, desk.message_id)
    letters = await thinking.write_closing(why, facts)
    await desk.close(
        outcome,
        letters.message_to_caller,
        letters.report_to_bank,
        evidence,
        urgent=False,
        **fields,
    )
