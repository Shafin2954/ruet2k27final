"""Someone asks for frozen money. The freeze is lifted only if the records support their story."""

from typing import Any

from dbos import DBOS

from app.cases import thinking
from app.cases.closing import close_case
from app.cases.desk import Desk
from app.cases.files import CaseRef, freeze_owner
from app.cases.freezing import HOLDS_MONEY
from app.cases.identity import hear_answers, passes_full_check
from app.cases.interview import Interview
from app.cases.lessons import lessons_about, show_lessons
from app.cases.planner import EvidenceBag
from app.cases.records import Records
from app.cases.signals import TRADERS
from app.durable import crash_report, step

SURE_ENOUGH = 65

_freeze_owner = step(freeze_owner)


@DBOS.workflow()
async def release_workflow(case: CaseRef, message_id: str, start_at: int) -> None:
    desk = Desk(case.run, f"case{case.pk}", case, message_id)
    desk.events_read = start_at
    async with crash_report(desk):
        await _work_on_release(desk, message_id)


async def _work_on_release(desk: Desk, message_id: str) -> None:
    message = (await desk.messages())[0]
    interview = Interview(desk, [message_id])
    records = Records(desk)
    await interview.read_files(message["attachments"])

    own = message["accounts"]
    wanted = [item for item in message["reading"]["account_ids"] if item not in own]
    accounts = wanted or own
    await records.open_accounts(accounts)
    frozen = [
        (account, freeze)
        for account in (records.accounts[item] for item in accounts if item in records.accounts)
        for freeze in account.get("freezes", account.get("own_freezes", []))
        if freeze["status"] in HOLDS_MONEY
    ]
    facts: dict[str, Any] = {
        "customer_text": [message["text"]],
        "write_in": message["reading"]["language"],
        "every_writer_owns_the_account": not wanted,
        "accounts_of_the_customer": accounts,
        "files_they_sent": [file.kind for file in interview.files],
    }
    if not frozen:
        reason = "There is no active freeze on the account."
        await desk.note("JUDGE", "Nothing to release", reason=reason)
        await close_case(desk, "REJECTED", facts | {"reason": reason}, accounts)
        return

    await interview.ask("SOURCE_OF_MONEY", "To compare the customer's explanation with the records")
    await interview.ask("TRANSACTION_ID", "To find the payment that was frozen")
    await hear_answers(desk, interview)
    if wanted:
        passed, reason = await passes_full_check(desk, interview, records, wanted[0])
        if not passed:
            await close_case(desk, "RELEASE_REFUSED", facts | {"reason": reason}, accounts)
            return

    lifted, reasons, doubts, traces = [], [], [], []
    for account, freeze in frozen:
        payment = _frozen_payment(
            records.books[account["account_id"]], freeze["amount"], interview, message
        )
        traces += [payment["ref"]] if payment else []
        done, reason, doubt = await _decide(
            desk, interview, records, message, account, freeze, payment
        )
        reasons.append(reason)
        doubts += [doubt] if doubt else []
        if done:
            lifted.append(freeze["freeze_id"])
    outcome = "RELEASED" if len(lifted) == len(frozen) else "RELEASE_REFUSED"
    facts |= {
        "reason": " ".join(reasons),
        "customer_explains": interview.answers.get("SOURCE_OF_MONEY", {}).get("text"),
        "what_we_did": "The freeze was already there before the customer wrote. "
        + ("We lifted it" if outcome == "RELEASED" else "We looked at it again and kept it")
        + f", because: {' '.join(reasons)}",
        "freezes_lifted": lifted,
        "freezes_asked": len(frozen),
        "freezes": [
            {"account": account["account_id"], "amount": freeze["amount"]}
            | {"document": freeze["basis"]}
            for account, freeze in frozen
        ],
        "unsure_about": " ".join(doubts) or None,
        "where_the_money_is": where_released_money_is(len(lifted), len(frozen)),
    }
    banks = {account["bank"] for account, _ in frozen}
    amount = sum(freeze["amount"] for _, freeze in frozen)
    await desk.describe(banks=banks, victim_account=accounts[0], frozen_amount=amount)
    await close_case(desk, outcome, facts, [*accounts, *traces, *interview.statements])


async def _decide(
    desk: Desk,
    interview: Interview,
    records: Records,
    message: dict[str, Any],
    account: dict[str, Any],
    freeze: dict[str, Any],
    payment: dict[str, Any] | None,
) -> tuple[bool, str, str | None]:
    """Judge one freeze, and lift it if it was a mistake. Returns (lifted, reason, doubt)."""
    account_id, bank = account["account_id"], account["bank"]
    sender = payment.get("other") if payment else None
    now, _, _ = await desk.clock()
    made_for = await _freeze_owner(desk.run, freeze["freeze_id"])
    playbook = await thinking.bank_playbook(desk.run, bank, now.date().isoformat())
    earlier = [
        {"at": t["at"][:10], "amount": t["amount"], "memo": t.get("memo")}
        for t in records.books[account_id]
        if sender and t.get("other") == sender and t is not payment
    ][:12]
    facts = {
        "customer_text": message["text"],
        "caller_says": interview.as_claims(),
        "freeze": {key: freeze[key] for key in ("amount", "kind", "basis", "status")},
        "made_tonight_for_a_theft_case": made_for is not None,
        "frozen_payment": payment,
        "earlier_payments_from_this_sender": earlier,
        "account": records.profile(account_id),
        "the_banks_condition": playbook.release_conditions if playbook else None,
        "corrections_by_bank_officers": await lessons_about("RELEASE"),
    }
    why = thinking.purpose("judge release", desk.run, desk.case, desk.message_id)
    verdict = await thinking.judge_release(why, facts)
    release = verdict.decision == "RELEASE" and verdict.confidence >= SURE_ENOUGH
    reason, doubt = verdict.reason, verdict.unsure_about
    decided_by = f"{verdict.confidence}% sure"
    if verdict.confidence < SURE_ENOUGH:
        doubt = doubt or reason
    veto = reason_to_keep(payment, earlier, made_for is not None, account.get("type"))
    if release and veto:
        release, reason, doubt = False, veto, f"The story may still be true: {verdict.reason}"
        decided_by = "our own check"
    document = [playbook.release_source] if playbook else []
    await show_lessons(desk, facts["corrections_by_bank_officers"], verdict.lessons_used)
    await desk.note(
        "JUDGE",
        f"{'The freeze was a mistake' if release else 'The freeze stays'} ({decided_by})",
        reason=reason,
        doubt=doubt,
        bank=bank,
        documents=document,
        evidence=[account_id, *([payment["ref"]] if payment else [])],
        detail=facts,
    )
    if doubt:
        await desk.describe(doubt=doubt)
    if not release:
        return False, reason, doubt

    bag = EvidenceBag()
    bag.add("ACCOUNT_CHECK", account_id)
    bag.add("TRACE", payment["ref"])
    bag.add("CALLER_STATEMENT", *interview.statements[:2])
    needed = playbook.release_evidence if playbook else []
    body = {
        "type": "RELEASE_FREEZE",
        "freeze_id": freeze["freeze_id"],
        "reason": verdict.reason,
        "evidence": bag.ids(needed or list(bag.by_kind)),
    }
    result = await desk.result_of(await desk.act(body))
    if result.get("status") == "ACCEPTED":
        freeze = freeze | {"status": "RELEASED"}
    else:  # refused, or no answer: ask the bank how the freeze stands now
        freeze = await desk.freeze(freeze["freeze_id"]) or freeze
    lifted = freeze["status"] == "RELEASED"
    await desk.save_freeze(freeze, bank)
    await desk.note(
        "RELEASED" if lifted else "REFUSED",
        f"{'Lifted' if lifted else 'Could not lift'} the freeze {freeze['freeze_id']}",
        ok=lifted,
        reason=result.get("reason") or result.get("error"),
        bank=bank,
        documents=document,
        evidence=body["evidence"],
    )
    return lifted, reason, doubt


def reason_to_keep(
    payment: dict[str, Any] | None, earlier: list[dict], ours: bool, account_type: str | None
) -> str | None:
    """Code's own check, whatever the AI says: a good story alone never frees stolen money."""
    if payment is None:
        return "We couldn't find the payment that this freeze holds."
    if ours and not earlier and account_type not in TRADERS:
        return (
            "This money was frozen tonight after a theft report, and its sender never paid "
            "this account before."
        )
    return None


def where_released_money_is(lifted: int, asked: int) -> str:
    """Said by code, because a customer acts on it."""
    if lifted == asked:
        return "In the customer's own account, where it always was. They can use it right away."
    if lifted:
        return "In the account. Only part of it can be used: the rest is still frozen."
    return "In the account, still frozen. It can't be used or taken out for now."


def _frozen_payment(
    book: list[dict[str, Any]], amount: int, interview: Interview, message: dict[str, Any]
) -> dict[str, Any] | None:
    """The payment that the freeze holds: the one that the customer names, or the same amount."""
    said = interview.answers.get("TRANSACTION_ID", {}).get("text", "")
    named = {*interview.transfer_ids, *message["reading"]["transfer_ids"]}
    incoming = [t for t in book if t["dir"] == "IN"]
    for transfer in incoming:
        if transfer["ref"] in named or transfer["ref"] in said:
            return transfer
    return next((t for t in incoming if t["amount"] == amount), None)
