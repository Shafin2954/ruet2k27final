"""The front desk: reads each customer message and sends it the right way.

Questions get an answer, reports and requests get a case, and a second report of the same theft
joins the first.
"""

from typing import Any

from dbos import DBOS, SetWorkflowID

from app.ai.reading import Reading
from app.cases import files, thinking
from app.cases.closing import close_case
from app.cases.desk import Desk
from app.cases.files import CaseRef, RunRef
from app.cases.identity import passes_full_check
from app.cases.interview import Interview
from app.cases.records import Records
from app.cases.release import release_workflow
from app.cases.theft import theft_workflow
from app.city.client import CityError
from app.city.gateway import city_for
from app.durable import crash_report, step
from app.rules.library import BANKS

_save_message = step(files.save_message)
_save_reply = step(files.save_reply)
_add_message = step(files.add_message)


@DBOS.workflow()
async def message_workflow(run: RunRef, event: dict[str, Any]) -> None:
    desk = Desk(run, f"msg{event['id']}", message_id=event["id"])
    async with crash_report(desk):
        await _receive(desk, event)


async def _receive(desk: Desk, event: dict[str, Any]) -> None:
    run = desk.run
    why = thinking.purpose("read message", run, None, event["id"])
    reading = await thinking.read_message(why, event)
    await _complete(desk, event, reading)
    await _save_message(run, event, reading.model_dump())
    await desk.note(
        "UNDERSTOOD",
        f"{_INTENTS[reading.intent]}: {reading.summary}",
        doubt="The message tries to give orders to the system. We treat it as text only."
        if reading.gives_orders_to_the_system
        else None,
        bank=event["bank"],
        detail=reading.model_dump(),
    )

    about_other = reading.about_someone_elses_account
    if reading.intent == "THEFT_REPORT":
        await _report(desk, event, reading)
    elif reading.intent == "RELEASE_REQUEST":
        case, _ = await _open_case(run, event, reading.model_dump(), "RELEASE")
        await _start(release_workflow, case, event)
    elif reading.intent == "ACCOUNT_DETAILS" and about_other:
        case, _ = await _open_case(run, event, reading.model_dump(), "DETAILS")
        await _start(details_workflow, case, event)
    else:
        await _answer(desk, event, reading)


async def _complete(desk: Desk, event: dict[str, Any], reading: Reading) -> None:
    """Correct the AI's reading with what the city knows for certain."""
    ref = event["transfer_ref"]
    if ref and ref not in reading.transfer_ids:
        reading.transfer_ids.insert(0, ref)
    own = event["customer"]["accounts"]
    others = [item for item in reading.account_ids if item not in own]
    if reading.intent == "THEFT_REPORT" and reading.transfer_ids:
        transfer = await desk.transfer(reading.transfer_ids[0])
        if transfer:
            reading.about_someone_elses_account = transfer["from_account"] not in own
    elif reading.intent == "ACCOUNT_DETAILS":
        reading.about_someone_elses_account |= bool(others)


async def _report(desk: Desk, event: dict[str, Any], reading: Reading) -> None:
    case, is_new = await _open_case(desk.run, event, reading.model_dump(), "THEFT")
    if is_new:
        await _start(theft_workflow, case, event)
        return
    if reading.about_someone_elses_account:
        # A relative may know only that we got the report: a case of their own keeps that private.
        own_case, _ = await _open_case(desk.run, event, reading.model_dump(), "DUPLICATE")
        desk.case = own_case
        await desk.note(
            "LINK",
            f"Same theft as case {case.city_id}",
            reason="The reported loss matches a case that is already being worked on.",
        )
        facts = {
            "customer_text": [event["text"]],
            "write_in": reading.language,
            "every_writer_owns_the_account": False,
            "reason": f"Case {case.city_id} already covers this theft.",
        }
        await close_case(desk, "DUPLICATE", facts, reading.transfer_ids)
        return
    desk.case = case
    await _add_message(case, event["id"])
    joined = await desk.add_message_in_city(event["id"])
    await desk.note("LINK", "One more message about the same theft", ok=joined)


@step
async def _open_case(
    run: RunRef, event: dict[str, Any], reading: dict[str, Any], kind: str
) -> tuple[CaseRef, bool]:
    """Open a case, or find the one that already covers this theft. Returns (case, is new)."""
    async with files.opening:
        mine = await files.case_of_message(run, event["id"])
        if mine is not None:
            return mine, True  # we crashed just after opening it
        if kind == "THEFT":
            same = await files.find_same_theft(run, event, reading)
            if same is not None:
                return same, False
        client = await city_for(run.pk)
        try:
            opened = await client.post(run.run_id, "/cases", {"message_ids": [event["id"]]})
        except CityError as error:
            if error.code != "MESSAGE_IN_CASE":
                raise
            opened = error.body
        claim = {
            "by_owner": not reading["about_someone_elses_account"],
            "owner": reading["owner_name"]
            if reading["about_someone_elses_account"]
            else event["customer"]["name"],
            "amount": reading["amount"],
            "transfers": reading["transfer_ids"],
            "accounts": reading["account_ids"]
            if reading["about_someone_elses_account"]
            else event["customer"]["accounts"],
        }
        case = await files.create_case(
            run,
            opened["case_id"],
            event["id"],
            kind=kind,
            headline=reading["summary"],
            claim=claim,
            banks={event["bank"]},
        )
        return case, True


async def _start(workflow, case: CaseRef, event: dict[str, Any]) -> None:
    with SetWorkflowID(f"case-{case.pk}"):
        await DBOS.start_workflow_async(workflow, case, event["id"], event["n"])


@DBOS.workflow()
async def details_workflow(case: CaseRef, message_id: str, start_at: int) -> None:
    """Someone asks about an account that isn't theirs."""
    desk = Desk(case.run, f"case{case.pk}", case, message_id)
    desk.events_read = start_at
    async with crash_report(desk):
        await _work_on_details(desk, message_id)


async def _work_on_details(desk: Desk, message_id: str) -> None:
    message = (await desk.messages())[0]
    wanted = [i for i in message["reading"]["account_ids"] if i not in message["accounts"]]
    records = Records(desk)
    await records.open_accounts(wanted)
    facts = {
        "customer_text": [message["text"]],
        "write_in": message["reading"]["language"],
        "every_writer_owns_the_account": False,
    }
    passed, reason = False, "The writer asks about another person's account without naming it."
    if wanted:
        interview = Interview(desk, [message_id])
        passed, reason = await passes_full_check(desk, interview, records, wanted[0])
    if passed:
        facts |= {
            "every_writer_owns_the_account": True,
            "accounts_of_the_customer": wanted,
            "account": records.profile(wanted[0]),
        }
        reason = "The writer passed the full check, so we may answer."
    await desk.note("JUDGE", "May share" if passed else "Nothing is shared", reason=reason)
    await close_case(desk, "REJECTED", facts | {"reason": reason}, wanted)


async def _answer(desk: Desk, event: dict[str, Any], reading: Reading) -> None:
    """Questions, thanks and a customer's own account: one reply, no case."""
    now, _, _ = await desk.clock()
    why = thinking.purpose("answer", desk.run, None, event["id"])
    facts: dict[str, Any] = {
        "city_time": f"{now:%A %Y-%m-%d %H:%M}",
        "bank": BANKS[event["bank"]],
        "customer_text": event["text"],
        "write_in": reading.language,
    }
    used: list[str] = []
    if reading.intent in ("THANKS", "SPAM"):
        facts["task"] = "Thank them in one or two short sentences. Nothing needs to be done."
        text = await thinking.write_update(why, facts)
    else:
        if reading.intent == "ACCOUNT_DETAILS":
            records = Records(desk)
            await records.open_accounts(event["customer"]["accounts"])
            facts["their_own_accounts"] = [
                records.profile(item) | {"balance": account.get("balance")}
                for item, account in records.accounts.items()
            ]
        day = now.date().isoformat()
        reply = await thinking.answer_question(
            why, desk.run, event["bank"], day, event["text"], facts
        )
        text, used = reply.answer, reply.used
    sent = await desk.reply(event["id"], text)
    await _save_reply(desk.run, event["id"], text)
    await desk.note(
        "REPLY", "Answered the customer", reason=text, ok=sent, bank=event["bank"], documents=used
    )


_INTENTS = {
    "THEFT_REPORT": "Theft report",
    "RELEASE_REQUEST": "Wants frozen money back",
    "ACCOUNT_DETAILS": "Asks about an account",
    "QUESTION": "Question",
    "THANKS": "Thanks",
    "SPAM": "Spam",
}
