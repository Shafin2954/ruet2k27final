"""Freezes must survive slow, silent and early-ending banks, without ever locking money twice."""

from datetime import datetime, timedelta

import pytest

from app.cases.freezing import Freezer
from app.cases.planner import EvidenceBag
from app.rules.library import Document
from app.rules.playbook import FreezeRoute, Playbook, _only_valid_routes, _without_false_cap

NOW = datetime(2027, 1, 1, 23, 0)
ACCOUNT = "XX-1"


class FakeDesk:
    """Writes down what was asked; `errors` are given back first."""

    def __init__(self, *errors: str):
        self.errors, self.sent = list(errors), []

    async def act(self, body):
        self.sent.append(body)
        if self.errors:
            return {"error": self.errors.pop(0)}
        return {"action_id": f"A-{len(self.sent)}"}

    async def note(self, *_, **__): ...

    async def save_freeze(self, *_): ...


def route(**changes) -> FreezeRoute:
    empty = dict.fromkeys(FreezeRoute.model_fields)
    basics = {"basis": "XX-M1", "kind": "PERMANENT", "evidence": ["TRACE"], "may_split": True}
    return FreezeRoute(**(empty | basics | {"confirm_evidence": [], "source": ""} | changes))


def freezer(desk: FakeDesk, *routes: FreezeRoute) -> Freezer:
    playbook = Playbook(
        routes=list(routes),
        release_evidence=[],
        release_conditions="",
        release_source="",
        usual_activity=[],
    )
    return Freezer(desk, "2027-01-01", _playbooks={"XX": playbook})


@pytest.fixture
def bag() -> EvidenceBag:
    bag = EvidenceBag()
    bag.add("TRACE", "TX-1")
    return bag


def answer(action: int, result: dict, at: datetime) -> dict:
    return {
        "kind": "ACTION_RESULT",
        "action_id": f"A-{action}",
        "result": result,
        "at": at.isoformat(),
    }


async def test_a_request_that_is_still_pending_is_never_sent_again(bag):
    desk = FakeDesk("BANK_TIMEOUT")
    work = freezer(desk, route())
    await work.secure(ACCOUNT, "XX", 50_000, bag, NOW, "")
    pending = {"account_id": ACCOUNT, "amount": 50_000, "sent_at": NOW.isoformat()}
    for minute in (2, 4, 6):
        now = NOW + timedelta(minutes=minute)
        await work.upkeep({ACCOUNT: bag}, now)
        listed = {"requests": [pending | {"status": "PENDING"}]}
        await work.take(answer(len(desk.sent), listed, now), {ACCOUNT: "XX"})
        await work.secure(ACCOUNT, "XX", 50_000, bag, now, "")
    now = NOW + timedelta(minutes=8)
    await work.upkeep({ACCOUNT: bag}, now)
    accepted = pending | {"status": "ACCEPTED", "freeze_id": "FZ-1", "kind": "PERMANENT"}
    await work.take(answer(len(desk.sent), {"requests": [accepted]}, now), {ACCOUNT: "XX"})
    assert [body["type"] for body in desk.sent].count("REQUEST_FREEZE") == 1
    assert work.secured(ACCOUNT) == 50_000


async def test_a_request_that_never_arrived_is_sent_again(bag):
    desk = FakeDesk("BANK_TIMEOUT")
    work = freezer(desk, route())
    await work.secure(ACCOUNT, "XX", 50_000, bag, NOW, "")
    now = NOW + timedelta(minutes=2)
    await work.upkeep({ACCOUNT: bag}, now)
    await work.take(answer(2, {"requests": []}, now), {ACCOUNT: "XX"})
    await work.secure(ACCOUNT, "XX", 50_000, bag, now, "")
    assert [body["type"] for body in desk.sent].count("REQUEST_FREEZE") == 2


async def test_a_temporary_freeze_is_renewed_long_before_its_written_end(bag):
    desk = FakeDesk()
    temporary = route(kind="TEMPORARY", lasts_minutes=30, confirm_evidence=["POLICE_REPORT"])
    work = freezer(desk, temporary)
    await work.secure(ACCOUNT, "XX", 50_000, bag, NOW, "")
    accepted = {"status": "ACCEPTED", "freeze_id": "FZ-1", "kind": "TEMPORARY"}
    await work.take(answer(1, accepted, NOW), {ACCOUNT: "XX"})
    await work.upkeep({ACCOUNT: bag}, NOW + timedelta(minutes=5))
    assert len(desk.sent) == 1
    await work.upkeep({ACCOUNT: bag}, NOW + timedelta(minutes=8))
    assert [body["type"] for body in desk.sent] == ["REQUEST_FREEZE"] * 2


def test_a_limit_that_an_approval_lifts_is_no_cap():
    assert (
        _without_false_cap(route(max_per_request=100, approval_above=100)).max_per_request is None
    )
    assert _without_false_cap(route(max_per_request=100)).max_per_request == 100
    assert _without_false_cap(route(max_per_request=500, approval_above=100)).max_per_request == 500


async def test_a_refused_channel_is_changed(bag):
    desk = FakeDesk()
    work = freezer(desk, route())
    await work.secure(ACCOUNT, "XX", 50_000, bag, NOW, "")
    refused = {"status": "REJECTED", "reason": "WRONG_CHANNEL"}
    await work.take(answer(1, refused, NOW), {ACCOUNT: "XX"})
    await work.secure(ACCOUNT, "XX", 50_000, bag, NOW, "")
    assert [body.get("channel") for body in desk.sent] == [None, "NIGHT"]


async def test_a_day_request_refused_at_night_goes_to_the_night_desk(bag):
    desk = FakeDesk()
    work = freezer(desk, route(night_channel_from="23:30", night_channel_until="06:00"))
    await work.secure(ACCOUNT, "XX", 50_000, bag, NOW.replace(minute=29), "")
    refused = {"status": "REJECTED", "reason": "WRONG_CHANNEL"}
    later = NOW.replace(minute=36)
    await work.take(answer(1, refused, later), {ACCOUNT: "XX"})
    await work.secure(ACCOUNT, "XX", 50_000, bag, later, "")
    assert [body.get("channel") for body in desk.sent] == [None, "NIGHT"]


async def test_we_wait_for_a_desk_that_opens_any_moment(bag):
    desk = FakeDesk()
    work = freezer(desk, route(night_channel_from="23:30", night_channel_until="06:00"))
    await work.secure(ACCOUNT, "XX", 50_000, bag, NOW.replace(minute=29, second=45), "")
    assert desk.sent == []
    await work.secure(ACCOUNT, "XX", 50_000, bag, NOW.replace(minute=30), "")
    assert [body["channel"] for body in desk.sent] == ["NIGHT"]


def test_day_and_night_are_one_route():
    day, night = route(), route(night_channel_from="23:30", night_channel_until="06:00")
    playbook = freezer(FakeDesk(), day, night)._playbooks["XX"]
    source = Document("XX-M1", "OHB", "", "2026-01-01", "2026-01-01", None, "")
    assert _only_valid_routes(playbook, [source]).routes == [night]
