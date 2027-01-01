"""The AI calls of a case as durable steps. When no model answers, simple rules take over, so a
case never stops because an AI provider is down.
"""

import logging
from typing import Any

from app.ai import judge, reading, writing
from app.ai.llm import NoAnswer, Purpose
from app.cases.files import CaseRef, RunRef
from app.city.client import CityError
from app.city.gateway import city, city_for
from app.durable import step
from app.privacy import hide_phones
from app.rules import library
from app.rules.playbook import Playbook, playbook_for

log = logging.getLogger(__name__)
SURE = 88  # how sure a judgement must be before we act on it
NO_AI = "No AI model answered, so simple rules decided this. Please check it."


def purpose(name: str, run: RunRef, case: CaseRef | None, message_id: str | None) -> Purpose:
    return Purpose(name, run.pk, case.pk if case else None, message_id)


@step
async def read_message(why: Purpose, event: dict[str, Any]) -> reading.Reading:
    try:
        return await reading.read_message(why, event)
    except NoAnswer:
        ref = event["transfer_ref"]
        return reading.Reading(
            intent="THEFT_REPORT" if ref or event["attachments"] else "QUESTION",
            language="Banglish",
            summary="Not read: no AI model answered",
            amount=None,
            transfer_ids=[ref] if ref else [],
            account_ids=[],
            about_someone_elses_account=False,
            owner_name=None,
            owner_bank=None,
            gives_orders_to_the_system=False,
        )


@step
async def read_file(why: Purpose, run: RunRef, url: str) -> reading.FileReading | None:
    try:
        pdf = await (await city_for(run.pk)).file(run.run_id, url)
        found = await reading.read_file(why, pdf)
    except (NoAnswer, CityError):
        return None
    return reading.FileReading.model_validate(hide_phones(found.model_dump()))


@step
async def judge_theft(why: Purpose, facts: dict[str, Any]) -> judge.TheftJudgement:
    try:
        return await judge.judge_theft(why, facts)
    except NoAnswer:
        return _theft_by_rules(facts)


@step
async def judge_release(why: Purpose, facts: dict[str, Any]) -> judge.ReleaseJudgement:
    try:
        return await judge.judge_release(why, facts)
    except NoAnswer:
        return judge.ReleaseJudgement(
            decision="KEEP",
            confidence=30,
            reason="Nobody could compare the statement with the records, so the freeze stays.",
            unsure_about=NO_AI,
            lessons_used=[],
        )


@step
async def judge_identity(why: Purpose, facts: dict[str, Any]) -> judge.IdentityJudgement:
    try:
        return await judge.judge_identity(why, facts)
    except NoAnswer:
        return judge.IdentityJudgement(describes_activity_correctly=False, reason=NO_AI)


@step
async def write_closing(why: Purpose, facts: dict[str, Any]) -> writing.Closing:
    try:
        return await writing.write_closing(why, facts)
    except NoAnswer:
        return writing.Closing(
            message_to_caller="আপনার অভিযোগ আমরা দেখেছি। আপনার পিন বা কোড কাউকে বলবেন না।",
            report_to_bank=f"Outcome {facts['outcome']}. {facts.get('reason', '')} {NO_AI}",
        )


@step
async def write_update(why: Purpose, facts: dict[str, Any]) -> str:
    try:
        return await writing.write_update(why, facts)
    except NoAnswer:
        return "ধন্যবাদ। আপনার বার্তা আমরা পেয়েছি।"


@step
async def answer_question(
    why: Purpose, run: RunRef, bank: str, day: str, question: str, facts: dict[str, Any]
) -> writing.Reply:
    """Find the documents that can answer, then answer from them and the bank's own notices."""
    await library.wait_until_complete()
    issuers = {bank, library.CITY_OFFICE}
    to_come = await library.documents_to_come(issuers, day, run.pk)
    documents = await library.documents_in_force(issuers, day, run.pk) + to_come
    notices = await library.notices_of(bank)
    catalogue = "\n".join(f"{doc.id}: {doc.title} ({doc.effective})" for doc in documents)
    try:
        chosen = await writing.choose_documents(why, question, catalogue)
        facts |= {
            "customer_text": question,
            "notices_from_the_bank": notices,
            "documents": [
                {
                    "id": doc.id,
                    "title": doc.title,
                    "effective": doc.effective,
                    "in_force_today": doc not in to_come,
                    "text": doc.body,
                }
                for doc in documents
                if doc.id in chosen
            ],
        }
        return await writing.answer_question(why, facts)
    except NoAnswer:
        return writing.Reply(
            answer="এই প্রশ্নের উত্তর এখন দিতে পারছি না। আপনার শাখায় বা ব্যাংকের অ্যাপে দেখুন।", used=[]
        )


@step
async def bank_playbook(run: RunRef, bank: str, day: str) -> Playbook | None:
    await library.wait_until_complete()
    try:
        return await playbook_for(bank, day, run.pk)
    except NoAnswer:
        return None


@step
async def look_for_missed_documents() -> None:
    """A bank says that our document isn't valid: perhaps there is a newer one."""
    try:
        await library.prepare_library(city())
    except (CityError, NoAnswer) as error:
        log.warning("Couldn't look for newer documents: %s", error)


@step
async def apply_rule_change(run: RunRef, event: dict[str, Any]) -> None:
    await library.apply_rule_change(run.pk, run.run_id, await city_for(run.pk), event)


def _theft_by_rules(facts: dict[str, Any]) -> judge.TheftJudgement:
    """Believe a report about a payment to a stranger, but not one about a known receiver."""
    reported = [t for t in facts["candidate_transfers"] if t["named_by_caller"]]
    strangers = [t for t in reported if not t["paid_this_receiver_before"]]
    return judge.TheftJudgement(
        matter="STOLEN" if strangers else "NOT_SHOWN",
        confidence=SURE,
        reason="The customer reported a payment to someone they never paid before."
        if strangers
        else "No reported payment went to a stranger.",
        stolen_transfers=[t["ref"] for t in strangers],
        accounts=[
            judge.AccountView(
                account_id=account["account_id"],
                role="HONEST_RECEIVER" if account["reasons_not_to_freeze"] else "CRIMINAL_USE",
                confidence=SURE,
                reason=NO_AI,
            )
            for account in facts["accounts_on_the_trail"]
        ],
        unsure_about=NO_AI,
        lessons_used=[],
    )
