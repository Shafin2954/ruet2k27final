"""Follows stolen money from account to account, using only bank records.

The newest money leaves first: once stolen money reaches an account, what goes out next is counted
as stolen until it is used up. Money that we hold frozen hasn't left: whatever leaves the account
beside it was the owner's own. Small everyday payments are skipped, so a shop that sold a thief a
snack never becomes part of the trail. But many small payments that add up are a way to hide money,
so those are followed.
"""

import heapq
from dataclasses import asdict, dataclass, field
from typing import Any

CASH = "CASH"
SMALLEST_HOP = 1000  # Taka
SMALLEST_SHARE = 0.05  # of the stolen money that the account received
SPLIT_SHARE = 0.2  # small payments that add up to this share are followed after all
MAX_ACCOUNTS = 30


@dataclass(frozen=True)
class Hop:
    """Stolen money moving once. `to` is None when a bank didn't tell us where it went."""

    ref: str
    at: str
    sender: str
    to: str | None
    to_bank: str
    amount: int


@dataclass
class Holding:
    """One account on the trail."""

    account_id: str
    bank: str
    received: int = 0
    passed_on: int = 0
    cashed_out: int = 0
    first_in: str = ""
    last_out: str | None = None
    refs: list[str] = field(default_factory=list)
    senders: list[str] = field(default_factory=list)

    @property
    def still_there(self) -> int:
        return self.received - self.passed_on - self.cashed_out


@dataclass
class Trail:
    hops: list[Hop] = field(default_factory=list)
    holdings: dict[str, Holding] = field(default_factory=dict)
    missing: set[str] = field(default_factory=set)
    stolen: int = 0

    @property
    def cashed_out(self) -> int:
        return sum(holding.cashed_out for holding in self.holdings.values())

    @property
    def out_of_sight(self) -> int:
        """Money that went on to an account a bank didn't name."""
        return sum(hop.amount for hop in self.hops if hop.to is None)

    def as_map(self) -> dict[str, Any]:
        """The trail as plain data, for the records and the money map."""
        return {
            "stolen": self.stolen,
            "cashed_out": self.cashed_out,
            "out_of_sight": self.out_of_sight,
            "hops": [asdict(hop) for hop in self.hops],
            "holdings": [
                {**asdict(holding), "still_there": holding.still_there}
                for holding in self.holdings.values()
            ],
        }


def follow(
    stolen: list[dict[str, Any]],
    books: dict[str, list[dict[str, Any]]],
    frozen: dict[str, int] | None = None,
) -> Trail:
    """Follow the stolen transfers through the account books we have.

    `books` holds each account's list of transfers. Accounts whose book we still need are in
    `missing`: fetch them and call this again. `frozen` is what we hold in each account.
    """
    trail = Trail(stolen=sum(transfer["amount"] for transfer in stolen))
    # (time, 0 for arriving or 1 for leaving, ref, sender, receiver, receiver's bank, amount)
    queue = [
        (t["at"], 0, t["ref"], t["from_account"], t["to_account"], t["to_bank"], t["amount"])
        for t in stolen
    ]
    heapq.heapify(queue)
    left_already = {transfer["ref"] for transfer in stolen}

    while queue:
        at, leaving, ref, sender, receiver, bank, amount = heapq.heappop(queue)
        if leaving:
            holding = trail.holdings[sender]
            if amount < SMALLEST_HOP or _everyday(holding, amount, books[sender]):
                continue
            amount = min(amount, holding.still_there - (frozen or {}).get(sender, 0))
            if amount <= 0:
                continue
            _leave(holding, receiver, amount, at)
        trail.hops.append(Hop(ref, at, sender, receiver, bank, amount))
        if receiver in (None, CASH):
            continue
        if receiver not in trail.holdings:
            if len(trail.holdings) >= MAX_ACCOUNTS:
                continue
            trail.holdings[receiver] = Holding(receiver, bank, first_in=at)
        _arrive(trail.holdings[receiver], ref, sender, amount)
        if receiver not in books:
            trail.missing.add(receiver)
            continue
        for entry in books[receiver]:
            if entry["dir"] == "OUT" and entry["at"] >= at and entry["ref"] not in left_already:
                left_already.add(entry["ref"])
                other = CASH if entry["other_bank"] == CASH else entry.get("other")
                event = (entry["at"], 1, entry["ref"], receiver, other, entry["other_bank"])
                heapq.heappush(queue, (*event, entry["amount"]))
    return trail


def _everyday(holding: Holding, amount: int, book: list[dict[str, Any]]) -> bool:
    """A payment too small to matter, unless the money is being split into many of them."""
    small = SMALLEST_SHARE * holding.received
    if amount >= small:
        return False
    parts = [
        entry["amount"]
        for entry in book
        if entry["dir"] == "OUT"
        and entry["at"] >= holding.first_in
        and SMALLEST_HOP <= entry["amount"] < small
    ]
    return sum(parts) < SPLIT_SHARE * holding.received


def _leave(holding: Holding, receiver: str | None, amount: int, at: str) -> None:
    holding.last_out = at
    if receiver == CASH:
        holding.cashed_out += amount
    else:
        holding.passed_on += amount


def _arrive(holding: Holding, ref: str, sender: str, amount: int) -> None:
    holding.received += amount
    holding.refs.append(ref)
    if sender not in holding.senders:
        holding.senders.append(sender)
