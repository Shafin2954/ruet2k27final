"""Turns a bank's documents into a playbook that code can follow and check.

The AI reads the documents once. Code then refuses any route whose basis isn't in force, so an
invented or outdated document can never reach a bank.
"""

import asyncio
import hashlib
import re
from collections import defaultdict
from typing import Literal

from pydantic import BaseModel, Field

from app.ai.llm import BACKUP, MAIN, SECOND, Model, Purpose, ask
from app.rules.library import BANKS, Document, documents_in_force
from app.store.database import transaction
from app.store.models import PlaybookRecord

Evidence = Literal["TRACE", "ACCOUNT_CHECK", "CALLER_STATEMENT", "POLICE_REPORT", "APPROVAL"]
CAREFUL = Model(MAIN.provider, MAIN.name, MAIN.input_price, MAIN.output_price, "high")
FRAUD_WORDS = re.compile(r"freez|ফ্রিজ", re.IGNORECASE)
_reading: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
RULE_VERSION = "4"  # change it when the prompt or the schema changes, to read the rules again


class FreezeRoute(BaseModel):
    """One way to get a freeze at this bank."""

    basis: str = Field(description="Id of the document to cite, exactly as the documents say")
    kind: Literal["PERMANENT", "TEMPORARY"]
    evidence: list[Evidence] = Field(description="Needed for every request, whatever the amount")
    max_per_request: int | None = Field(
        description="Most Taka in one request, when nothing allows more: no approval, no report"
    )
    may_split: bool = Field(
        description="True if more money may be frozen with several requests on one account"
    )
    approval_above: int | None = Field(description="Above this amount an APPROVAL is needed first")
    police_report_above: int | None = Field(
        description="Above this amount the REQUEST itself needs a POLICE_REPORT"
    )
    lasts_minutes: int | None = Field(description="For a temporary freeze: how long it lasts")
    confirm_evidence: list[Evidence] = Field(
        description="For a temporary freeze: needed to confirm it, whatever the amount"
    )
    confirm_police_report_above: int | None = Field(
        description="For a temporary freeze: above this amount CONFIRMING needs a POLICE_REPORT"
    )
    night_channel_from: str | None = Field(
        description="HH:MM from which requests must use the NIGHT channel, if the bank has one"
    )
    night_channel_until: str | None = Field(description="HH:MM when the NIGHT channel ends")
    source: str = Field(description="The sentences this comes from, quoted briefly, with ids")


class UsualActivity(BaseModel):
    account_type: str = Field(description="In capitals, such as STUDENT")
    monthly_total: int | None
    largest_payment: int | None


class Playbook(BaseModel):
    """What a bank accepts tonight."""

    routes: list[FreezeRoute]
    release_evidence: list[Evidence]
    release_conditions: str = Field(description="What must be true for a release, in one sentence")
    release_source: str = Field(description="Id of the document with the release rules")
    usual_activity: list[UsualActivity]


INSTRUCTIONS = """You turn a bank's own documents into a precise playbook for freezing stolen money.
All documents given are in force today and come from this bank.

How they combine:
- A circular wins over a manual. The later effective date wins. Parts that a later document does
  not change stay valid.
- List every route that is allowed today as its own entry. A manual and a circular can both offer a
  valid route. Leave out a route that a later document replaced or refuses.
- `basis` is the id the documents tell you to cite for that route.
- TRACE: the transfer that brought the money. ACCOUNT_CHECK: a look-up of the receiving account.
  CALLER_STATEMENT: what the caller says. POLICE_REPORT: a GD copy. APPROVAL: from a duty manager.
- Amount limits: "up to and including 25,000 needs only a trace, above it a police report" means
  evidence [TRACE] and police_report_above 25000.
- "May freeze up to 100,000 on its own; more needs an approval" means approval_above 100000 and
  max_per_request null, because more is possible. Use max_per_request only for a limit that no
  approval or report can lift.
- If the documents forbid splitting or allow one request for an account, may_split is false.
  If they say nothing about it, may_split is true.
- A night channel belongs to the route it changes: one entry, not one for day and one for night.
- Never invent a rule. Use null when the documents say nothing."""


async def playbook_for(bank: str, day: str, run_pk: int | None = None) -> Playbook:
    """The bank's playbook on a day. Read by the AI once, then reused while its sources stay."""
    async with _reading[bank]:
        return await _read_or_reuse(bank, day, run_pk)


async def _read_or_reuse(bank: str, day: str, run_pk: int | None) -> Playbook:
    documents = [
        document
        for document in await documents_in_force({bank}, day, run_pk)
        if FRAUD_WORDS.search(document.body)
    ]
    fingerprint = _fingerprint(documents)
    async with transaction() as session:
        saved = await session.get(PlaybookRecord, fingerprint)
    if saved is not None:
        return Playbook.model_validate(saved.playbook)

    texts = "\n\n".join(
        f"=== {document.id}, effective {document.effective}: {document.title}\n{document.body}"
        for document in documents
    )
    draft = await ask(
        Purpose("read bank rules", run_pk),
        Playbook,
        INSTRUCTIONS,
        f"Bank: {BANKS[bank]} ({bank})\n\n{texts}",
        timeout=60,
        models=(CAREFUL, SECOND, BACKUP),
    )
    playbook = _only_valid_routes(draft, documents)
    async with transaction() as session:
        await session.merge(
            PlaybookRecord(
                fingerprint=fingerprint,
                bank=bank,
                sources=[document.id for document in documents],
                playbook=playbook.model_dump(),
            )
        )
    return playbook


def _only_valid_routes(playbook: Playbook, documents: list[Document]) -> Playbook:
    valid = {document.id for document in documents}
    routes = [_without_false_cap(route) for route in playbook.routes if route.basis in valid]
    at_night = {(route.basis, route.kind) for route in routes if route.night_channel_from}
    routes = [r for r in routes if r.night_channel_from or (r.basis, r.kind) not in at_night]
    cited = [item for item in sorted(valid) if item in playbook.release_source]
    release_source = cited[0] if cited else ""
    return playbook.model_copy(update={"routes": routes, "release_source": release_source})


def _without_false_cap(route: FreezeRoute) -> FreezeRoute:
    """A rule for larger amounts proves that larger amounts are possible."""
    steps = [step for step in (route.approval_above, route.police_report_above) if step is not None]
    if route.max_per_request is None or not steps or route.max_per_request > max(steps):
        return route
    return route.model_copy(update={"max_per_request": None})


def _fingerprint(documents: list[Document]) -> str:
    digest = hashlib.sha256(RULE_VERSION.encode())
    for document in documents:
        digest.update(f"{document.id}|{document.effective}|{document.body}".encode())
    return digest.hexdigest()
