"""Chooses how to ask a bank for a freeze, from its playbook and our evidence. No AI here."""

from dataclasses import dataclass, field
from datetime import datetime, time

from app.rules.playbook import FreezeRoute, Playbook

NOT_WORTH_FREEZING = 500  # Taka


@dataclass
class EvidenceBag:
    """The ids we can show a bank, by kind."""

    by_kind: dict[str, list[str]] = field(default_factory=dict)

    def add(self, kind: str, *ids: str) -> None:
        known = self.by_kind.setdefault(kind, [])
        known += [item for item in ids if item not in known]

    def has(self, kind: str) -> bool:
        return bool(self.by_kind.get(kind))

    def ids(self, kinds: list[str]) -> list[str]:
        return list(dict.fromkeys(item for kind in kinds for item in self.by_kind.get(kind, [])))


@dataclass(frozen=True)
class Request:
    """A freeze request that meets the bank's rule."""

    amount: int
    route: FreezeRoute
    evidence: list[str]
    channel: str | None


@dataclass(frozen=True)
class Waiting:
    """What is missing before any route is open."""

    missing: list[str]
    route: FreezeRoute


def plan_request(
    playbook: Playbook,
    amount: int,
    bag: EvidenceBag,
    now: datetime,
    refused: frozenset[str] = frozenset(),
    no_police_report: bool = False,
) -> Request | Waiting | None:
    """The best request now, what to wait for, or None when the bank offers no way.

    A permanent freeze comes first, because it can't run out. `refused` names routes (by basis)
    that the bank already rejected for this account. If no police report will ever come, a freeze
    up to the amount that needs none saves at least that part.
    """
    routes = [route for route in playbook.routes if route.basis not in refused]
    routes.sort(key=lambda route: route.kind != "PERMANENT")
    closest: Waiting | None = None
    for route in routes:
        part = min(amount, route.max_per_request or amount)
        if no_police_report and route.kind == "PERMANENT":
            part = min(part, route.police_report_above or part)
        needed = needed_for_request(route, part)
        missing = [kind for kind in needed if not bag.has(kind)]
        if not missing:
            return Request(part, route, bag.ids(needed), channel_for(route, now))
        if closest is None or _easier(missing, closest.missing):
            closest = Waiting(missing, route)
    return closest


def needed_for_request(route: FreezeRoute, amount: int) -> list[str]:
    needed = list(route.evidence)
    if route.approval_above is not None and amount > route.approval_above:
        needed.append("APPROVAL")
    if route.police_report_above is not None and amount > route.police_report_above:
        needed.append("POLICE_REPORT")
    return list(dict.fromkeys(needed))


def needed_to_confirm(route: FreezeRoute, amount: int) -> list[str]:
    """For a temporary freeze the confirming rule counts; under a new rule, the request's rule."""
    if route.kind == "PERMANENT":
        return needed_for_request(route, amount)
    needed = list(route.confirm_evidence)
    limit = route.confirm_police_report_above
    if limit is not None and amount > limit:
        needed.append("POLICE_REPORT")
    return list(dict.fromkeys(needed))


def channel_for(route: FreezeRoute, now: datetime) -> str | None:
    if not (route.night_channel_from and route.night_channel_until):
        return None
    start, end = (
        time.fromisoformat(route.night_channel_from),
        time.fromisoformat(route.night_channel_until),
    )
    clock = now.time()
    at_night = clock >= start or clock < end if start > end else start <= clock < end
    return "NIGHT" if at_night else None


def _easier(missing: list[str], other: list[str]) -> bool:
    """A police report takes the longest to get; the fewer missing things the better."""
    return ("POLICE_REPORT" in missing, len(missing)) < ("POLICE_REPORT" in other, len(other))
