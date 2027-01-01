"""The bank records that one case has looked at, kept fresh while money may still move."""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from app.cases.desk import Desk
from app.cases.signals import account_signals, reasons_not_to_freeze
from app.cases.tracing import CASH, Trail, follow

LOOK_BACK = timedelta(hours=24)  # some people only notice the next morning
WORTH_A_LOOK = 500  # Taka


@dataclass
class Records:
    desk: Desk
    accounts: dict[str, dict[str, Any]] = field(default_factory=dict)
    books: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    transfers: dict[str, dict[str, Any]] = field(default_factory=dict)

    async def transfer(self, ref: str) -> dict[str, Any] | None:
        if ref not in self.transfers:
            found = await self.desk.transfer(ref)
            if found is None:
                return None
            self.transfers[ref] = found
        return self.transfers[ref]

    async def open_accounts(self, account_ids: list[str]) -> None:
        """Look up accounts that we haven't seen in this case."""
        new = [item for item in dict.fromkeys(account_ids) if item not in self.accounts]
        new = [item for item in new if item and item != CASH]
        found = await asyncio.gather(*(self.desk.account(item) for item in new))
        books = await asyncio.gather(*(self.desk.book(item) for item in new))
        for account_id, account, book in zip(new, found, books, strict=True):
            if account is not None:
                self.accounts[account_id] = account
                self.books[account_id] = book
                await self._name_receivers(account_id)

    async def refresh(self, account_ids: list[str], since: str) -> None:
        """Read the newest transfers again. Older ones can't change."""
        known = [item for item in account_ids if item in self.books]
        fresh = await asyncio.gather(*(self.desk.book(item, since) for item in known))
        accounts = await asyncio.gather(*(self.desk.account(item) for item in known))
        for account_id, newer, account in zip(known, fresh, accounts, strict=True):
            refs = {transfer["ref"] for transfer in self.books[account_id]}
            added = [transfer for transfer in newer if transfer["ref"] not in refs]
            self.books[account_id] = added + self.books[account_id]
            if account is not None:
                self.accounts[account_id] = account
            if added:
                await self._name_receivers(account_id)

    async def follow(self, stolen_refs: list[str], frozen: dict[str, int]) -> Trail:
        """Follow stolen transfers, looking up every account they reach."""
        stolen = [t for ref in stolen_refs if (t := await self.transfer(ref)) is not None]
        while True:
            trail = follow(stolen, self.books, frozen)
            unseen = [item for item in sorted(trail.missing) if item not in self.accounts]
            if not unseen:
                return trail
            await self.open_accounts(unseen)
            if not any(item in self.accounts for item in unseen):
                return trail

    async def candidates(self, accounts: list[str], named: list[str], now: datetime) -> list[str]:
        """Payments that might belong to the theft: what the caller named, and the latest others."""
        found = [ref for ref in named if await self.transfer(ref)]
        for account_id in accounts:
            for entry in self.books.get(account_id, []):
                recent = now - datetime.fromisoformat(entry["at"]) <= LOOK_BACK
                if entry["dir"] != "OUT" or not recent or entry["amount"] < WORTH_A_LOOK:
                    continue
                if entry["ref"] not in found and entry["other_bank"] != CASH:
                    if await self.transfer(entry["ref"]):
                        found.append(entry["ref"])
        return found

    def paid_before(self, transfer: dict[str, Any]) -> bool:
        """Did the sender and the receiver deal with each other before this payment?"""
        for entry in self.books.get(transfer["from_account"], []):
            if entry["ref"] == transfer["ref"]:
                if entry.get("dealt_before"):
                    return True
            elif entry.get("other") == transfer["to_account"] and entry["at"] < transfer["at"]:
                return True
        return False

    def signals(self, trail: Trail, victims: set[str]) -> list[dict[str, Any]]:
        """Facts about every account on the trail, with the reasons that protect honest people."""
        found = []
        for account_id, holding in trail.holdings.items():
            if account_id not in self.accounts:
                continue
            account = self.accounts[account_id]
            shared = self._sharing_phone(account_id, list(trail.holdings))
            facts = account_signals(holding, account, self.books[account_id], shared)
            from_victim = bool(victims & set(holding.senders))
            facts["reasons_not_to_freeze"] = reasons_not_to_freeze(facts, from_victim)
            found.append(facts)
        return found

    def profile(self, account_id: str) -> dict[str, Any]:
        """The caller's own account, for comparing the story with the records."""
        account = self.accounts[account_id]
        wanted = ("account_id", "bank", "type", "opened", "monthly", "sim_changed")
        recent = [
            {
                "ref": t["ref"],
                "at": t["at"][:16],
                "direction": t["dir"],
                "amount": t["amount"],
                "other": t.get("other"),
                "memo": t.get("memo"),
            }
            for t in self.books[account_id][:25]
        ]
        return {key: account.get(key) for key in wanted} | {
            "regular_payers": regular_payers(self.books[account_id]),
            "latest_transfers": recent,
        }

    def _sharing_phone(self, account_id: str, others: list[str]) -> list[str]:
        phone = self.accounts[account_id].get("phone")
        return [
            other
            for other in others
            if phone and other != account_id and self.accounts.get(other, {}).get("phone") == phone
        ]

    async def _name_receivers(self, account_id: str) -> None:
        """A bank that isn't connected leaves out who got the money. The transfer itself tells."""
        for entry in self.books[account_id][:15]:
            if entry["dir"] == "OUT" and "other" not in entry and entry["other_bank"] != CASH:
                found = await self.transfer(entry["ref"])
                if found:
                    entry["other"] = found["to_account"]


def regular_payers(book: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Who paid this account more than once in its whole history: an employer, a regular buyer."""
    payments: dict[str, list[dict[str, Any]]] = {}
    for entry in book:
        if entry["dir"] == "IN" and entry.get("other"):
            payments.setdefault(entry["other"], []).append(entry)
    regular = [
        {
            "payer": payer,
            "times": len(entries),
            "amounts": sorted({entry["amount"] for entry in entries}),
            "first": min(entry["at"] for entry in entries)[:10],
            "last": max(entry["at"] for entry in entries)[:10],
            "memos": sorted({entry["memo"] for entry in entries if entry.get("memo")}),
        }
        for payer, entries in payments.items()
        if len(entries) > 1
    ]
    return sorted(regular, key=lambda payer: payer["amounts"][-1], reverse=True)[:10]
