"""Gets freezes, keeps them alive and makes them permanent. Only code decides here: the amounts,
the document and the evidence come from the records and the bank's playbook.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from app.cases import thinking
from app.cases.desk import Desk
from app.cases.planner import (
    NOT_WORTH_FREEZING,
    EvidenceBag,
    Request,
    Waiting,
    channel_for,
    needed_to_confirm,
    plan_request,
)
from app.city.clock import parse
from app.rules.playbook import FreezeRoute, Playbook

HOLDS_MONEY = {"STARTING", "ACTIVE", "UNDER_REVIEW"}
RENEW_AFTER = 0.25  # of the written time: a bank may end a freeze well before its own rule says
DEFAULT_MINUTES = 30
ASK_AGAIN_AFTER = timedelta(minutes=3)
ASK_THE_LIST_AFTER = timedelta(minutes=1)
MAX_TRIES = 4
DESK_CHANGE = timedelta(seconds=30)  # a request can arrive this much later than we sent it


@dataclass
class Attempt:
    """A request that a bank is working on."""

    kind: str  # REQUEST, CONFIRM, ESCALATE or LIST
    account_id: str
    amount: int
    sent_at: datetime
    basis: str = ""
    freeze_id: str = ""
    evidence: list[str] = field(default_factory=list)
    channel: str | None = None
    check_at: datetime | None = None  # when no answer came: when to look for it


@dataclass
class Held:
    """A freeze of ours."""

    freeze_id: str
    account_id: str
    bank: str
    amount: int
    kind: str
    basis: str
    status: str
    renew_at: datetime | None = None
    next_try: datetime | None = None


@dataclass
class Freezer:
    desk: Desk
    day: str
    held: dict[str, Held] = field(default_factory=dict)
    working: dict[str, Attempt] = field(default_factory=dict)  # by action id
    unclear: list[Attempt] = field(default_factory=list)  # no answer: it may have worked
    approvals: dict[str, str] = field(default_factory=dict)  # account -> AP- id
    refused: dict[str, set[str]] = field(default_factory=dict)  # account -> refused documents
    wrong_channel: dict[str, str | None] = field(default_factory=dict)  # bank -> refused channel
    tries: dict[str, int] = field(default_factory=dict)
    missing: dict[str, Waiting] = field(default_factory=dict)  # account -> what it waits for
    no_police_report: bool = False  # the caller told us that there won't be one
    _playbooks: dict[str, Playbook | None] = field(default_factory=dict)

    # --- what we have ---

    def secured(self, account_id: str, permanent_only: bool = False) -> int:
        return sum(
            freeze.amount
            for freeze in self.held.values()
            if freeze.account_id == account_id
            and freeze.status in HOLDS_MONEY
            and (not permanent_only or (freeze.kind == "PERMANENT" and freeze.status == "ACTIVE"))
        )

    @property
    def frozen(self) -> dict[str, int]:
        """What we hold in each account."""
        return {f.account_id: self.secured(f.account_id) for f in self.held.values()}

    @property
    def total_for_good(self) -> int:
        return sum(self.secured(item, True) for item in {f.account_id for f in self.held.values()})

    @property
    def busy(self) -> bool:
        return bool(self.working or self.unclear)

    def _pending(self, account_id: str) -> int:
        attempts = [*self.working.values(), *self.unclear]
        return sum(a.amount for a in attempts if a.account_id == account_id and a.kind == "REQUEST")

    async def playbook(self, bank: str) -> Playbook | None:
        if self._playbooks.get(bank) is None:
            self._playbooks[bank] = await thinking.bank_playbook(self.desk.run, bank, self.day)
        return self._playbooks[bank]

    # --- asking for freezes ---

    async def secure(
        self, account_id: str, bank: str, amount: int, bag: EvidenceBag, now: datetime, why: str
    ) -> None:
        """Ask for a freeze of stolen money that isn't frozen yet, if the bank's rule is met."""
        left = amount - self.secured(account_id) - self._pending(account_id)
        self.missing.pop(account_id, None)
        if left < NOT_WORTH_FREEZING or self.tries.get(account_id, 0) >= MAX_TRIES:
            return
        playbook = await self.playbook(bank)
        if playbook is None:
            return
        bag = self._with_approval(bag, account_id)
        refused = frozenset(self.refused.get(account_id, set()))
        plan = plan_request(playbook, left, bag, now, refused, self.no_police_report)
        if plan is None:
            return
        if not plan.route.may_split and self._asked_before(account_id):
            return
        if isinstance(plan, Waiting):
            self.missing[account_id] = plan
            if "APPROVAL" in plan.missing:
                await self._escalate(account_id, bank, left, bag, now)
            return
        if channel_for(plan.route, now + DESK_CHANGE) != plan.channel:
            return  # the night desk opens or closes any moment: ask right after that
        await self._request(account_id, bank, plan, now, why)

    def _asked_before(self, account_id: str) -> bool:
        return self._pending(account_id) > 0 or self.secured(account_id) > 0

    def _with_approval(self, bag: EvidenceBag, account_id: str) -> EvidenceBag:
        if account_id not in self.approvals:
            return bag
        return EvidenceBag(bag.by_kind | {"APPROVAL": [self.approvals[account_id]]})

    async def _request(
        self, account_id: str, bank: str, plan: Request, now: datetime, why: str
    ) -> None:
        self.tries[account_id] = self.tries.get(account_id, 0) + 1
        body = {
            "type": "REQUEST_FREEZE",
            "account_id": account_id,
            "amount": plan.amount,
            "basis": plan.route.basis,
            "evidence": plan.evidence,
        }
        channel = plan.channel
        if bank in self.wrong_channel and channel == self.wrong_channel[bank]:
            channel = None if channel else "NIGHT"
        if channel:
            body["channel"] = channel
        attempt = Attempt(
            "REQUEST",
            account_id,
            plan.amount,
            now,
            plan.route.basis,
            evidence=plan.evidence,
            channel=channel,
        )
        kind = plan.route.kind.lower()
        await self._send(body, attempt, f"Asked {bank} for a {kind} freeze", why, bank)

    async def _escalate(
        self, account_id: str, bank: str, amount: int, bag: EvidenceBag, now: datetime
    ) -> None:
        if any(a.kind == "ESCALATE" and a.account_id == account_id for a in self.working.values()):
            return
        evidence = bag.ids(["TRACE", "ACCOUNT_CHECK", "CALLER_STATEMENT"])
        body = {
            "type": "ESCALATE",
            "account_id": account_id,
            "amount": amount,
            "evidence": evidence,
        }
        attempt = Attempt("ESCALATE", account_id, amount, now, evidence=evidence)
        reason = "The bank's rule wants a duty manager's approval for an amount this large."
        await self._send(body, attempt, "Asked the duty manager for approval", reason, bank)

    async def _send(
        self, body: dict[str, Any], attempt: Attempt, title: str, why: str, bank: str
    ) -> None:
        started = await self.desk.act(body)
        problem = started.get("error")
        if problem is None:
            self.working[started["action_id"]] = attempt
        elif problem == "BANK_TIMEOUT" and attempt.kind == "REQUEST":
            attempt.check_at = attempt.sent_at + ASK_THE_LIST_AFTER
            self.unclear.append(attempt)
        await self.desk.note(
            attempt.kind,
            f"{title}: {attempt.amount:,} Tk on {attempt.account_id}",
            reason=why,
            ok=problem is None,
            doubt=f"The bank didn't take it: {problem}" if problem else None,
            bank=bank,
            documents=[attempt.basis] if attempt.basis else [],
            evidence=attempt.evidence,
        )

    # --- hearing back ---

    async def take(self, event: dict[str, Any], bank_of: dict[str, str]) -> bool:
        """Handle an event about our freezes. Returns whether it was one of ours."""
        if event["kind"] == "ACTION_RESULT" and event["action_id"] in self.working:
            attempt = self.working.pop(event["action_id"])
            bank = bank_of.get(attempt.account_id, "")
            handler = {
                "REQUEST": self._on_request,
                "CONFIRM": self._on_confirm,
                "ESCALATE": self._on_approval,
                "LIST": self._on_list,
            }[attempt.kind]
            await handler(attempt, event["result"], parse(event["at"]), bank)
            return True
        if event["kind"] == "FREEZE_LAPSED" and event["freeze_id"] in self.held:
            held = self.held[event["freeze_id"]]
            held.status = "LAPSED"
            await self._save(held)
            await self.desk.note(
                "LAPSED", f"Freeze {held.freeze_id} ended unconfirmed", ok=False, bank=held.bank
            )
            return True
        if event["kind"] == "RULE_CHANGE":
            return await self._on_rule_change(event)
        return False

    async def _on_request(
        self, attempt: Attempt, result: dict[str, Any], now: datetime, bank: str
    ) -> None:
        if result["status"] != "ACCEPTED":
            await self._on_refusal(attempt, result["reason"], bank)
            return
        await self._adopt(attempt, result, now, bank)

    async def _adopt(
        self, attempt: Attempt, result: dict[str, Any], now: datetime, bank: str
    ) -> None:
        route = await self._route(bank, attempt.basis)
        lasts = timedelta(minutes=(route and route.lasts_minutes) or DEFAULT_MINUTES)
        temporary = result["kind"] == "TEMPORARY"
        held = Held(
            result["freeze_id"],
            attempt.account_id,
            bank,
            attempt.amount,
            result["kind"],
            attempt.basis,
            "ACTIVE",
            now + lasts * RENEW_AFTER if temporary else None,
        )
        self.held[held.freeze_id] = held
        self.tries[attempt.account_id] = 0
        await self._save(held)
        renewed = "Renewed" if result.get("renewed") else "Frozen"
        kind = "temporary, until it is confirmed" if temporary else "permanent"
        await self.desk.note(
            "FROZEN",
            f"{renewed}: {attempt.amount:,} Tk on {attempt.account_id} ({kind})",
            bank=bank,
            documents=[attempt.basis],
            evidence=attempt.evidence,
        )

    async def _on_refusal(self, attempt: Attempt, reason: str, bank: str) -> None:
        await self.desk.note(
            "REFUSED",
            f"{bank} refused the freeze on {attempt.account_id}: {reason}",
            ok=False,
            bank=bank,
            documents=[attempt.basis],
            evidence=attempt.evidence,
        )
        # The bank's answer beats our reading of its documents: don't use this document again.
        if reason in ("BASIS_INVALID", "POLICE_REPORT_REQUIRED", "OVER_LIMIT", "EVIDENCE_MISSING"):
            self.refused.setdefault(attempt.account_id, set()).add(attempt.basis)
        if reason == "BASIS_INVALID":
            await thinking.look_for_missed_documents()
            self._playbooks.pop(bank, None)
        if reason == "WRONG_CHANNEL":
            self.wrong_channel[bank] = attempt.channel
        if reason == "DUPLICATE_REQUEST":
            self.tries[attempt.account_id] = MAX_TRIES

    async def _on_approval(
        self, attempt: Attempt, result: dict[str, Any], now: datetime, bank: str
    ) -> None:
        approved = result["status"] == "APPROVED"
        if approved:
            self.approvals[attempt.account_id] = result["evidence_id"]
        else:
            self.tries[attempt.account_id] = MAX_TRIES
        await self.desk.note(
            "APPROVAL",
            f"Approval for {attempt.account_id}: {result['status'].lower()}",
            ok=approved,
            bank=bank,
            evidence=[result["evidence_id"]] if approved else [],
        )

    async def _on_rule_change(self, event: dict[str, Any]) -> bool:
        await thinking.apply_rule_change(self.desk.run, event)
        self._playbooks.pop(event["bank"], None)
        for refused in self.refused.values():
            refused.discard(event["document"]["id"])
        ours = [self.held[item] for item in event["freezes_under_review"] if item in self.held]
        for held in ours:
            held.status = "UNDER_REVIEW"
            held.next_try = None
            await self._save(held)
            await self.desk.note(
                "RULE",
                f"{event['bank']} replaced {event['withdrawn']}: freeze {held.freeze_id} "
                "must be confirmed again",
                bank=event["bank"],
                documents=[event["document"]["id"]],
            )
        return bool(ours)

    # --- keeping freezes alive ---

    async def upkeep(self, bags: dict[str, EvidenceBag], now: datetime) -> None:
        """Confirm what can be confirmed, renew what runs out, and clear up unanswered requests."""
        for held in list(self.held.values()):
            needs_work = held.status == "UNDER_REVIEW" or (
                held.status == "ACTIVE" and held.kind == "TEMPORARY"
            )
            if needs_work and held.account_id in bags:
                await self._confirm_or_renew(held, bags[held.account_id], now)
        for attempt in list(self.unclear):
            listing = any(a.kind == "LIST" for a in self.working.values())
            if not listing and now >= attempt.check_at:
                await self._send(
                    {"type": "LIST_REQUESTS"},
                    Attempt("LIST", attempt.account_id, attempt.amount, now),
                    "Checked whether the unanswered request reached the bank",
                    "The bank didn't answer, so the request may or may not have worked.",
                    "",
                )

    async def _confirm_or_renew(self, held: Held, bag: EvidenceBag, now: datetime) -> None:
        for attempt in self.working.values():
            renewing = attempt.kind == "REQUEST" and attempt.account_id == held.account_id
            if renewing or attempt.freeze_id == held.freeze_id:
                return
        if held.next_try and now < held.next_try:
            return
        route = await self._route_to_confirm(held, bag)
        if route is not None:
            evidence = bag.ids(needed_to_confirm(route, held.amount))
            body = {
                "type": "CONFIRM_FREEZE",
                "freeze_id": held.freeze_id,
                "basis": route.basis,
                "evidence": evidence,
            }
            attempt = Attempt(
                "CONFIRM", held.account_id, held.amount, now, route.basis, held.freeze_id, evidence
            )
            held.next_try = now + ASK_AGAIN_AFTER * 2
            why = "All the evidence that the bank's rule asks for is here."
            await self._send(body, attempt, f"Asked {held.bank} to confirm", why, held.bank)
        elif held.renew_at and held.status == "ACTIVE" and now >= held.renew_at:
            route = await self._route(held.bank, held.basis)
            if route is None:
                return
            held.next_try = now + ASK_AGAIN_AFTER * 2
            plan = Request(held.amount, route, bag.ids(list(route.evidence)), None)
            why = "The temporary freeze can't be confirmed yet, so we renew it well before it ends."
            self.tries[held.account_id] = 0
            await self._request(held.account_id, held.bank, plan, now, why)

    async def _route_to_confirm(self, held: Held, bag: EvidenceBag) -> FreezeRoute | None:
        """A rule under which this freeze can become permanent with the evidence we have."""
        playbook = await self.playbook(held.bank)
        bag = self._with_approval(bag, held.account_id)
        routes = playbook.routes if playbook else []
        if held.status == "ACTIVE":  # a temporary freeze follows the document that allowed it
            routes = [route for route in routes if route.basis == held.basis]
        for route in routes:
            if all(bag.has(kind) for kind in needed_to_confirm(route, held.amount)):
                return route
        return None

    async def _on_confirm(
        self, attempt: Attempt, result: dict[str, Any], now: datetime, bank: str
    ) -> None:
        held = self.held[attempt.freeze_id]
        accepted = result["status"] == "ACCEPTED"
        if accepted:
            held.kind, held.status, held.renew_at = "PERMANENT", "ACTIVE", None
            held.basis = attempt.basis
        elif result["reason"] == "FREEZE_ENDED":
            held.status = "LAPSED"
        await self._save(held)
        await self.desk.note(
            "CONFIRMED" if accepted else "REFUSED",
            f"Freeze {held.freeze_id} is permanent now"
            if accepted
            else f"{bank} didn't confirm {held.freeze_id}: {result['reason']}",
            ok=accepted,
            bank=bank,
            documents=[attempt.basis],
            evidence=attempt.evidence,
        )

    async def _on_list(
        self, attempt: Attempt, result: dict[str, Any], now: datetime, bank: str
    ) -> None:
        """Compare the banks' own lists with what we never got an answer to."""
        waiting, self.unclear = self.unclear, []
        for lost in waiting:
            found = [
                request
                for request in result["requests"]
                if request["account_id"] == lost.account_id
                and request["amount"] == lost.amount
                and request.get("freeze_id") not in self.held
                and parse(request["sent_at"]) >= lost.sent_at - timedelta(minutes=1)
            ]
            request = found[-1] if found else {"status": "NOT_THERE"}
            await self.desk.note(
                "CHECKED",
                f"The unanswered request on {lost.account_id}: {request['status'].lower()}",
                bank=bank,
            )
            if request["status"] == "PENDING":
                lost.check_at = now + ASK_THE_LIST_AFTER
                self.unclear.append(lost)
            elif request["status"] == "ACCEPTED":
                await self._adopt(lost, request, now, bank)
            elif request["status"] == "REJECTED":
                await self._on_refusal(lost, request["reason"], bank)

    async def check_with_banks(self) -> None:
        """Before closing: believe the banks, not our notes."""
        for held in self.held.values():
            found = await self.desk.freeze(held.freeze_id)
            if found is not None:
                held.kind, held.status = found["kind"], found["status"]
                await self._save(held)

    async def _route(self, bank: str, basis: str) -> FreezeRoute | None:
        playbook = await self.playbook(bank)
        routes = playbook.routes if playbook else []
        return next((route for route in routes if route.basis == basis), None)

    async def _save(self, held: Held) -> None:
        freeze = {
            "freeze_id": held.freeze_id,
            "account_id": held.account_id,
            "amount": held.amount,
            "kind": held.kind,
            "status": held.status,
            "basis": held.basis,
        }
        await self.desk.save_freeze(freeze, held.bank)
