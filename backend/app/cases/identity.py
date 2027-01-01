"""The full check for someone who doesn't own an account (City Notice 2)."""

from datetime import datetime, timedelta
from typing import Any

from app.cases import thinking
from app.cases.desk import Desk
from app.cases.interview import Interview
from app.cases.records import Records

SIM_IS_FRESH = timedelta(hours=72)


async def passes_full_check(
    desk: Desk, interview: Interview, records: Records, account_id: str
) -> tuple[bool, str]:
    """The code sent to the owner's phone, and a correct description of recent activity."""
    account = records.accounts.get(account_id)
    if account is None or account["view"] != "FULL":
        return False, "We can't check the owner of this account."
    sent = await desk.result_of(await desk.act({"type": "SEND_CODE", "account_id": account_id}))
    await desk.note("CHECK", f"Sent a one-time code to the registered phone of {account_id}")
    await interview.ask("ONE_TIME_CODE", "Only the owner's phone received the code")
    await interview.ask("RECENT_ACTIVITY", "Someone who may know the account can describe it")
    await hear_answers(desk, interview)

    said = interview.answers.get("ONE_TIME_CODE", {}).get("text", "")
    knows_code = bool(sent.get("code")) and sent["code"] in said
    knows_account, reason = await _knows_activity(desk, interview, records, account_id)
    now, _, _ = await desk.clock()
    fresh_sim = _sim_changed_lately(account, now)
    # A correct code proves nothing after a SIM change, so then only knowledge counts.
    passed = knows_account and (knows_code or fresh_sim)
    await desk.note(
        "CHECK",
        "The writer passed the full check" if passed else "The writer failed the full check",
        reason=f"Code {'correct' if knows_code else 'not given'}. {reason}",
        documents=["CN-02"],
    )
    return passed, "The writer doesn't own the account and did not pass the full check."


async def hear_answers(desk: Desk, interview: Interview, patience_minutes: int = 9) -> None:
    """Wait for the caller's answers, but never forever."""
    now, _, _ = await desk.clock()
    patience = now + timedelta(minutes=patience_minutes)
    while any(interview.waiting_for(info) for info in interview.asked):
        for event in await desk.wait(1):
            await interview.take(event)
        now, _, over = await desk.clock()
        if over or now > patience:
            return


async def _knows_activity(
    desk: Desk, interview: Interview, records: Records, account_id: str
) -> tuple[bool, str]:
    said = interview.answers.get("RECENT_ACTIVITY", {}).get("text")
    if not said:
        return False, "Recent activity not described."
    facts = {"they_say": said, "records": records.profile(account_id)}
    why = thinking.purpose("check identity", desk.run, desk.case, desk.message_id)
    verdict = await thinking.judge_identity(why, facts)
    return verdict.describes_activity_correctly, verdict.reason


def _sim_changed_lately(account: dict[str, Any], now: datetime) -> bool:
    changed = account.get("sim_changed")
    return bool(changed) and now - datetime.fromisoformat(changed) < SIM_IS_FRESH
