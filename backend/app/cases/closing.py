"""Closes a case: one message to the caller and one report to the bank."""

from typing import Any

from app.cases import thinking
from app.cases.desk import Desk
from app.privacy import hide_other_accounts

ONLY_RECEIVED = """The reader doesn't own the account (City Notice 2). Tell them only that their
report was received, and that the account's owner should contact the bank. Don't say or hint what
was found or done, or that anyone else has reported it."""


async def close_case(
    desk: Desk, outcome: str, facts: dict[str, Any], evidence: list[str], **fields: Any
) -> None:
    facts = {"outcome": outcome, **facts}
    why = thinking.purpose("write closing", desk.run, desk.case, desk.message_id)
    letters = await thinking.write_closing(why, facts)
    english = facts.get("write_in") == "English"
    to_caller = hide_other_accounts(
        letters.message_to_caller,
        facts.get("accounts_of_the_customer", []),
        "another account" if english else "অন্য একটি অ্যাকাউন্ট",
    )
    if not facts.get("every_writer_owns_the_account", True):
        # This writer never sees the case, so there is nothing that it could give away.
        safe = {"task": ONLY_RECEIVED, "write_in": facts["write_in"]}
        to_caller = await thinking.write_update(why, safe)
    await desk.close(
        outcome,
        to_caller,
        letters.report_to_bank,
        evidence,
        urgent=False,
        **fields,
    )
