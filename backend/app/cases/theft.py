"""A theft case, from the report to the closing. One durable workflow for each case.

It believes records before words: look up, judge, freeze what code allows, and keep watching until
the run is nearly over, because money moves on and banks change their rules. Closing is final.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from dbos import DBOS

from app.ai.judge import AccountView, TheftJudgement
from app.cases import thinking
from app.cases.closing import close_case
from app.cases.desk import Desk
from app.cases.files import CaseRef
from app.cases.freezing import Freezer
from app.cases.interview import Interview
from app.cases.lessons import lessons_about, show_lessons
from app.cases.planner import NOT_WORTH_FREEZING, EvidenceBag
from app.cases.records import Records
from app.cases.tracing import CASH, Trail
from app.durable import crash_report

SURE_OF_ACCOUNT = 60
CLOSE_BEFORE_END = timedelta(minutes=5)
CLOSE_IF_SAFE = timedelta(minutes=12)  # leaves time to close even if we are restarted
LOOK_AGAIN = timedelta(minutes=2)
MAX_JUDGEMENTS = 8


@dataclass
class TheftCase:
    """What the workflow knows. Rebuilt by replay after a crash, so it needs no saving itself."""

    desk: Desk
    interview: Interview
    records: Records
    freezer: Freezer
    messages: list[dict[str, Any]]
    trail: Trail = field(default_factory=Trail)
    verdict: TheftJudgement | None = None
    judged: set[str] = field(default_factory=set)  # what the last judgement had seen
    judgements: int = 0
    looked_at: datetime | None = None

    # --- facts ---

    @property
    def named(self) -> list[str]:
        """Transfers that the callers or their files name."""
        ids = [ref for m in self.messages for ref in m["reading"]["transfer_ids"]]
        ids += self.interview.transfer_ids
        answer = self.interview.answers.get("TRANSACTION_ID", {}).get("text", "")
        ids += [word.strip(".,:;()") for word in answer.split() if word.startswith("TX-")]
        return list(dict.fromkeys(ids))

    @property
    def victim_accounts(self) -> list[str]:
        """The accounts that lost money: the caller's own, unless they report for someone else."""
        accounts = []
        for message in self.messages:
            if message["is_owner"]:
                accounts += message["accounts"]
            else:
                accounts += message["reading"]["account_ids"]
        senders = [
            t["from_account"] for ref in self.named if (t := self.records.transfers.get(ref))
        ]
        return [item for item in dict.fromkeys([*senders, *accounts]) if item != CASH]

    async def look(self, now: datetime) -> None:
        """Bring the trail up to date."""
        self.looked_at = now
        for ref in self.named:
            await self.records.transfer(ref)
        await self.records.open_accounts(self.victim_accounts)
        if self.trail.holdings:
            since = (now - timedelta(minutes=20)).isoformat()
            watched = [h.account_id for h in self.trail.holdings.values()]
            await self.records.refresh(watched, since)
        refs = (
            self.verdict.stolen_transfers
            if self.verdict and self.verdict.stolen_transfers
            else await self._suspicious(now)
        )
        self.trail = await self.records.follow(refs, self.freezer.frozen)

    async def _suspicious(self, now: datetime) -> list[str]:
        refs = await self.records.candidates(self.victim_accounts, self.named, now)
        return [
            ref
            for ref in refs
            if ref in self.named or not self.records.paid_before(self.records.transfers[ref])
        ]

    async def facts(self, now: datetime) -> dict[str, Any]:
        refs = await self.records.candidates(self.victim_accounts, self.named, now)
        transfers = [self.records.transfers[ref] for ref in refs]
        victims = set(self.victim_accounts)
        return {
            "city_time": now.isoformat()[:16],
            "reports": [
                {
                    "text": message["text"],
                    "sent_at": message["at"],
                    "writer_owns_the_account": message["is_owner"],
                }
                for message in self.messages
            ],
            "caller_says": self.interview.as_claims(),
            "customer_accounts": [
                self.records.profile(item) for item in victims if item in self.records.accounts
            ],
            "candidate_transfers": [
                t
                | {
                    "named_by_caller": t["ref"] in self.named,
                    "paid_this_receiver_before": self.records.paid_before(t),
                }
                for t in transfers
            ],
            "money_trail": self.trail.as_map()["hops"],
            "accounts_on_the_trail": self.records.signals(self.trail, victims),
            "corrections_by_bank_officers": await lessons_about("THEFT"),
        }

    # --- judgement ---

    async def judge(self, now: datetime) -> None:
        """Ask the AI again only when there is something new to judge."""
        seen = {*self.trail.holdings, *self.interview.answers, *self.named}
        undecided = self.verdict is None or not self.stolen
        new_account = any(
            h.still_there >= NOT_WORTH_FREEZING and h.account_id not in self.judged
            for h in self.trail.holdings.values()
        )
        news = seen - self.judged
        if not news or not (undecided or new_account) or self.judgements >= MAX_JUDGEMENTS:
            return
        if not self.named and not self.trail.hops and self.interview.waiting_for("TRANSACTION_ID"):
            return
        self.judged = seen
        self.judgements += 1
        facts = await self.facts(now)
        why = thinking.purpose("judge theft", self.desk.run, self.desk.case, self.desk.message_id)
        verdict = await thinking.judge_theft(why, facts)
        candidates = {t["ref"] for t in facts["candidate_transfers"]}
        verdict.stolen_transfers = [r for r in verdict.stolen_transfers if r in candidates]
        self.verdict = verdict
        await show_lessons(self.desk, facts["corrections_by_bank_officers"], verdict.lessons_used)
        await self.desk.note(
            "JUDGE",
            f"{_MATTERS[verdict.matter]} ({verdict.confidence}% sure)",
            reason=verdict.reason,
            doubt=verdict.unsure_about,
            evidence=verdict.stolen_transfers,
            detail={
                "accounts": [view.model_dump() for view in verdict.accounts],
                "facts": facts["accounts_on_the_trail"],
            },
        )
        if verdict.matter == "STOLEN":
            self.trail = await self.records.follow(verdict.stolen_transfers, self.freezer.frozen)

    @property
    def stolen(self) -> bool:
        if self.verdict is None or self.verdict.matter != "STOLEN":
            return False
        if not self.verdict.stolen_transfers:
            return False
        return self.verdict.confidence >= thinking.SURE

    def targets(self) -> list[tuple[str, str, int, str]]:
        """Accounts whose stolen money should be frozen: (account, bank, amount, reason)."""
        if not self.stolen:
            return []
        facts = self.records.signals(self.trail, set(self.victim_accounts))
        protected = {f["account_id"]: f["reasons_not_to_freeze"] for f in facts}
        found = []
        for view in self.verdict.accounts:
            holding = self.trail.holdings.get(view.account_id)
            if holding is None or protected.get(view.account_id):
                continue
            if not _criminal(view) and not self._unclear_but_paid_by_victim(view):
                continue
            amount = holding.still_there
            account = self.records.accounts.get(view.account_id, {})
            if "balance" in account:
                frozen = self.freezer.secured(view.account_id)
                amount = min(amount, max(account["balance"], frozen))
            found.append((view.account_id, holding.bank, amount, view.reason))
        return found

    def _unclear_but_paid_by_victim(self, view: AccountView) -> bool:
        """A freeze needs only a light check, because it can be undone (City Notice 2)."""
        senders = self.trail.holdings[view.account_id].senders
        return view.role == "UNCLEAR" and bool(set(senders) & set(self.victim_accounts))

    # --- acting ---

    def evidence(self, account_id: str) -> EvidenceBag:
        bag = EvidenceBag()
        bag.add("TRACE", *self.trail.holdings[account_id].refs)
        bag.add("ACCOUNT_CHECK", account_id)
        bag.add("CALLER_STATEMENT", *self.interview.statements[:2])
        bag.add("POLICE_REPORT", *self._matching_reports())
        return bag

    def _matching_reports(self) -> list[str]:
        """Police reports whose amount and transfer agree with our records."""
        stolen = set(self.verdict.stolen_transfers) if self.verdict else set()
        amounts = {self.trail.stolen, *(self.records.transfers[r]["amount"] for r in stolen)}
        return [
            file.id
            for file in self.interview.files
            if file.kind == "POLICE_REPORT"
            and (file.transfer_id in stolen or (not file.transfer_id and file.amount in amounts))
        ]

    async def act(self, now: datetime) -> None:
        self.freezer.no_police_report = "POLICE_REPORT" in self.interview.nothing
        targets = self.targets()
        for account_id, bank, amount, reason in targets:
            if amount >= NOT_WORTH_FREEZING:
                await self._ask_for_police_report(bank, amount)
                bag = self.evidence(account_id)
                await self.freezer.secure(account_id, bank, amount, bag, now, reason)
        held = {freeze.account_id for freeze in self.freezer.held.values()}
        bags = {item: self.evidence(item) for item in held if item in self.trail.holdings}
        await self.freezer.upkeep(bags, now)

    async def _ask_for_police_report(self, bank: str, amount: int) -> None:
        playbook = await self.freezer.playbook(bank)
        for route in playbook.routes if playbook else []:
            limits = (route.police_report_above, route.confirm_police_report_above)
            if any(limit is not None and amount > limit for limit in limits):
                why = f"{bank} wants a police report for a freeze this large ({route.basis})."
                await self.interview.ask("POLICE_REPORT", why)
                return

    async def ask_what_is_missing(self) -> None:
        story = "To compare the story with the records. Some banks also need it as evidence."
        await self.interview.ask("HOW_IT_HAPPENED", story)
        if not self.named and not self.trail.hops:
            await self.interview.ask("TRANSACTION_ID", "Nobody named the payment yet.")

    # --- the end ---

    @property
    def all_is_safe(self) -> bool:
        """Every stolen taka is frozen for good, and no answer is on its way."""
        return (
            self.stolen
            and not self.freezer.busy
            and self.freezer.total_for_good >= self.trail.stolen
        )

    def finished(self, now: datetime, ends: datetime) -> bool:
        if now >= ends - (CLOSE_IF_SAFE if self.all_is_safe else CLOSE_BEFORE_END):
            return True
        if self.freezer.busy or self.freezer.held or self.interview.waiting_for("HOW_IT_HAPPENED"):
            return False
        if self.interview.waiting_for("TRANSACTION_ID") or self.verdict is None:
            return False
        if not self.stolen:
            return not self.interview.later  # a promised answer can still change our mind
        # Nothing left to save: everything was taken out, or reached only honest people.
        return all(amount < NOT_WORTH_FREEZING for _, _, amount, _ in self.targets())

    def outcome(self) -> str:
        if not self.stolen:
            return "REJECTED"
        saved = self.freezer.total_for_good
        if saved >= self.trail.stolen:
            return "RECOVERED"
        return "PARTIAL" if saved else "LOST"

    async def update_file(self) -> None:
        """Keep our own record current, so officers can follow the case while it runs."""
        banks = {m["bank"] for m in self.messages}
        banks |= {
            self.records.accounts[a]["bank"]
            for a in self.victim_accounts
            if a in self.records.accounts
        }
        banks |= {holding.bank for holding in self.trail.holdings.values()}
        money_map = self.trail.as_map() | {
            "reported": self.named,
            "victims": self.victim_accounts,
            "roles": {v.account_id: v.role for v in self.verdict.accounts} if self.verdict else {},
        }
        await self.desk.describe(
            banks=banks,
            victim_account=next(iter(self.victim_accounts), None),
            stolen_amount=self.trail.stolen if self.stolen else None,
            frozen_amount=sum(self.freezer.secured(a) for a in self.trail.holdings),
            urgent=self.stolen and any(a >= NOT_WORTH_FREEZING for _, _, a, _ in self.targets()),
            doubt=self._doubt(),
            money_map=money_map,
        )

    def _doubt(self) -> str | None:
        if self.verdict is None:
            return None
        unclear = [
            f"We froze {view.account_id}, but its owner may be honest: {view.reason}"
            for view in self.verdict.accounts
            if view.role == "UNCLEAR" and self.freezer.secured(view.account_id)
        ]
        if unclear or self.verdict.unsure_about:
            return " ".join([*unclear, self.verdict.unsure_about or ""]).strip()
        return self.verdict.reason if self.verdict.confidence < thinking.SURE else None


@DBOS.workflow()
async def theft_workflow(case: CaseRef, message_id: str, start_at: int) -> None:
    desk = Desk(case.run, f"case{case.pk}", case, message_id)
    desk.events_read = start_at
    async with crash_report(desk):
        await _work_on_theft(desk, message_id)


async def _work_on_theft(desk: Desk, message_id: str) -> None:
    messages = await desk.messages()
    now, ends, over = await desk.clock()
    work = TheftCase(
        desk,
        Interview(desk, [message_id]),
        Records(desk),
        Freezer(desk, now.date().isoformat()),
        messages,
    )
    await work.interview.read_files([file for m in messages for file in m["attachments"]])

    while not over:
        if work.looked_at is None or now - work.looked_at >= LOOK_AGAIN:
            await work.look(now)
        await work.ask_what_is_missing()
        await work.judge(now)
        now, ends, over = await desk.clock()  # judging can take a minute of city time
        await work.act(now)
        await work.update_file()
        if work.finished(now, ends):
            break
        for event in await desk.wait(1):
            bank_of = {a: h.bank for a, h in work.trail.holdings.items()}
            ours = await work.interview.take(event) or await work.freezer.take(event, bank_of)
            if ours:
                work.looked_at = None  # something changed: look again at once
        latest = await desk.messages()
        if len(latest) > len(work.messages):
            work.messages = latest
            work.interview.message_ids = [message["id"] for message in latest]
            work.looked_at = None
        now, ends, over = await desk.clock()

    await work.freezer.check_with_banks()
    await work.update_file()
    await close_case(desk, work.outcome(), _closing_facts(work), _closing_evidence(work))


def _criminal(view: AccountView) -> bool:
    return view.role == "CRIMINAL_USE" and view.confidence >= SURE_OF_ACCOUNT


def where_stolen_money_is(stolen: int, frozen: int, cashed_out: int) -> str:
    """Said by code, because a customer acts on it."""
    if not stolen:
        return "The records don't confirm a theft, so we froze nothing. We can't return the money."
    parts = [f"{stolen:,} Tk left the customer's account and has not come back."]
    if frozen:
        part = "All of it" if frozen >= stolen else f"{frozen:,} Tk of it"
        parts.append(f"{part} is frozen in accounts that received it: nobody can take it out.")
    if cashed_out:
        parts.append(f"{cashed_out:,} Tk was taken out as cash before it could be frozen.")
    if stolen > frozen + cashed_out:
        parts.append(f"{stolen - frozen - cashed_out:,} Tk could not be frozen.")
    return " ".join(parts)


def _closing_facts(work: TheftCase) -> dict[str, Any]:
    verdict = work.verdict
    return {
        "customer_text": [message["text"] for message in work.messages],
        "write_in": work.messages[0]["reading"]["language"],
        "every_writer_owns_the_account": all(message["is_owner"] for message in work.messages),
        "accounts_of_the_customer": work.victim_accounts,
        "files_they_sent": [file.kind for file in work.interview.files],
        "what_it_was": verdict.matter if verdict else "We couldn't find the payment",
        "reason": verdict.reason if verdict else "",
        "unsure_about": verdict.unsure_about if verdict else None,
        "stolen_total": work.trail.stolen if work.stolen else 0,
        "frozen_for_good": work.freezer.total_for_good,
        "stolen_money_taken_out_as_cash": work.trail.cashed_out if work.stolen else 0,
        "where_the_money_is": where_stolen_money_is(
            work.trail.stolen if work.stolen else 0,
            work.freezer.total_for_good,
            work.trail.cashed_out if work.stolen else 0,
        ),
        "stolen_transfers": verdict.stolen_transfers if verdict and work.stolen else [],
        "path_of_the_money": work.trail.as_map()["hops"],
        "accounts": [view.model_dump() for view in verdict.accounts] if verdict else [],
        "freezes": [
            {
                "freeze": held.freeze_id,
                "account": held.account_id,
                "bank": held.bank,
                "amount": held.amount,
                "kind": held.kind,
                "status": held.status,
                "document": held.basis,
            }
            for held in work.freezer.held.values()
        ],
    }


def _closing_evidence(work: TheftCase) -> list[str]:
    refs = [hop.ref for hop in work.trail.hops]
    accounts = [item for item in work.trail.holdings if item in work.records.accounts]
    reports = work._matching_reports()
    approvals = list(work.freezer.approvals.values())
    found = [*refs, *accounts, *work.interview.statements, *reports, *approvals]
    return list(dict.fromkeys(found))[:20]


_MATTERS = {
    "STOLEN": "The money was stolen",
    "DISPUTE": "Not a theft: a dispute between people who know each other",
    "NOT_SHOWN": "The records don't show a theft",
}
