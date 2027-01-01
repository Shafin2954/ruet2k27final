"""A freeze request always meets the bank's rule, and nothing else is sent."""

from datetime import datetime

from app.cases.planner import EvidenceBag, Request, Waiting, needed_to_confirm, plan_request
from app.rules.playbook import FreezeRoute, Playbook

EVENING = datetime(2027, 1, 1, 23, 0)


def route(**changes) -> FreezeRoute:
    fields = {name: None for name in FreezeRoute.model_fields}
    fields |= {
        "basis": "RULE-1",
        "kind": "PERMANENT",
        "evidence": ["TRACE"],
        "may_split": False,
        "confirm_evidence": [],
        "source": "",
    }
    return FreezeRoute(**fields | changes)


def book(*routes: FreezeRoute) -> Playbook:
    return Playbook(
        routes=list(routes),
        release_evidence=[],
        release_conditions="",
        release_source="",
        usual_activity=[],
    )


TEMPORARY = route(
    basis="RULE-2",
    kind="TEMPORARY",
    evidence=["TRACE", "CALLER_STATEMENT"],
    confirm_evidence=["TRACE"],
    confirm_police_report_above=25_000,
    lasts_minutes=30,
)
STRICT = route(police_report_above=25_000)


def bag(**kinds) -> EvidenceBag:
    return EvidenceBag({kind: [item] for kind, item in kinds.items()})


def test_a_trace_is_enough_when_the_rule_says_so():
    plan = plan_request(book(route()), 20_000, bag(TRACE="TX-1", POLICE_REPORT="F-1"), EVENING)
    assert isinstance(plan, Request)
    assert (plan.amount, plan.evidence, plan.channel) == (20_000, ["TX-1"], None)


def test_exactly_the_limit_needs_no_police_report():
    plan = plan_request(book(STRICT, TEMPORARY), 25_000, bag(TRACE="TX-1"), EVENING)
    assert isinstance(plan, Request) and plan.route.kind == "PERMANENT"


def test_above_the_limit_the_temporary_freeze_comes_first():
    evidence = bag(TRACE="TX-1", CALLER_STATEMENT="ST-1")
    plan = plan_request(book(STRICT, TEMPORARY), 25_001, evidence, EVENING)
    assert isinstance(plan, Request) and plan.route.basis == "RULE-2"


def test_without_any_police_report_the_allowed_part_is_saved():
    plan = plan_request(
        book(STRICT, TEMPORARY), 40_000, bag(TRACE="TX-1"), EVENING, no_police_report=True
    )
    assert isinstance(plan, Request) and plan.amount == 25_000


def test_large_amounts_wait_for_approval():
    plan = plan_request(book(route(approval_above=100_000)), 130_000, bag(TRACE="TX-1"), EVENING)
    assert isinstance(plan, Waiting) and plan.missing == ["APPROVAL"]


def test_an_amount_over_the_limit_is_cut_to_it():
    plan = plan_request(book(route(max_per_request=50_000)), 80_000, bag(TRACE="TX-1"), EVENING)
    assert isinstance(plan, Request) and plan.amount == 50_000


def test_night_channel_runs_over_midnight():
    night = book(route(night_channel_from="23:30", night_channel_until="06:00"))
    channels = {}
    for clock in ((23, 29), (23, 30), (5, 59), (6, 0)):
        now = EVENING.replace(hour=clock[0], minute=clock[1])
        channels[clock] = plan_request(night, 9_000, bag(TRACE="TX-1"), now).channel
    assert channels == {(23, 29): None, (23, 30): "NIGHT", (5, 59): "NIGHT", (6, 0): None}


def test_a_refused_document_is_not_used_again():
    assert (
        plan_request(book(route()), 9_000, bag(TRACE="T"), EVENING, frozenset({"RULE-1"})) is None
    )


def test_confirming_a_large_temporary_freeze_needs_the_police_report():
    assert needed_to_confirm(TEMPORARY, 25_000) == ["TRACE"]
    assert needed_to_confirm(TEMPORARY, 25_001) == ["TRACE", "POLICE_REPORT"]
