"""Closes a case: one message to the caller and one report to the bank."""

from typing import Any

from app.cases import thinking
from app.cases.desk import Desk
from app.privacy import hide_other_accounts

ONLY_RECEIVED = """The reader doesn't own the account (City Notice 2). Tell them only that their
report was received, and that the account's owner should contact the bank. Don't say or hint what
was found or done, or that anyone else has reported it."""
REFUSED = """The customer asked us to unfreeze money in their own account, and we kept the freeze,
because the bank's records don't show that the money is what they say. Say so without blaming them.
Say where the money is. Then name the one paper that would prove their own explanation (salary: a
letter from the employer; a sale: the sale paper; money from family: the sending receipt), and say
that the bank can look again if they bring it. Give no safety advice. Don't hint at a reason that
isn't written here."""
SHOWN_AFTER_REFUSAL = ("write_in", "customer_text", "customer_explains", "where_the_money_is")


async def close_case(
    desk: Desk, outcome: str, facts: dict[str, Any], evidence: list[str], **fields: Any
) -> None:
    facts = {"outcome": outcome, **facts}
    why = thinking.purpose("write closing", desk.run, desk.case, desk.message_id)
    letters = await thinking.write_closing(why, facts)
    english = facts.get("write_in") == "English"
    to_caller = letters.message_to_caller
    if not facts.get("every_writer_owns_the_account", True):
        # This writer never sees the case, so there is nothing that it could give away.
        safe = {"task": ONLY_RECEIVED, "write_in": facts["write_in"]}
        to_caller = await thinking.write_update(why, safe)
    elif outcome == "RELEASE_REFUSED":
        # A thief must not learn from us that the theft was reported, so this writer isn't told.
        safe = {name: facts[name] for name in SHOWN_AFTER_REFUSAL if facts.get(name)}
        to_caller = await thinking.write_update(why, {"task": REFUSED, **safe})
    elif facts.get("unsure_about"):
        # Our doubts are for the bank. A victim shouldn't read that we question their story.
        sure = {name: value for name, value in facts.items() if name != "unsure_about"}
        to_caller = (await thinking.write_closing(why, sure)).message_to_caller
    to_caller = hide_other_accounts(
        to_caller,
        facts.get("accounts_of_the_customer", []),
        "another account" if english else "অন্য একটি অ্যাকাউন্ট",
    )
    await desk.close(
        outcome,
        to_caller,
        letters.report_to_bank,
        evidence,
        urgent=False,
        **fields,
    )
