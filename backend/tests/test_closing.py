"""Who hears what at the end of a case, and when that end comes."""

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from app.ai.writing import Closing
from app.cases import thinking
from app.cases.closing import close_case
from app.cases.release import where_released_money_is
from app.cases.theft import TheftCase, where_stolen_money_is
from app.privacy import hide_other_accounts


class FakeDesk:
    run = case = message_id = None

    async def close(self, outcome, to_caller, to_bank, evidence, **_):
        self.to_caller = to_caller


@pytest.mark.parametrize("owns", [True, False])
async def test_only_owners_hear_the_result(monkeypatch, owns):
    async def write_closing(why, facts):
        return Closing(message_to_caller="We froze 50,000 Tk", report_to_bank="Report")

    async def write_update(why, facts):
        assert set(facts) == {"task", "write_in"}
        return "We got your report"

    monkeypatch.setattr(thinking, "purpose", lambda *_: None)
    monkeypatch.setattr(thinking, "write_closing", write_closing)
    monkeypatch.setattr(thinking, "write_update", write_update)
    desk = FakeDesk()
    facts = {"every_writer_owns_the_account": owns, "write_in": "English"}
    await close_case(desk, "RECOVERED", facts, [])
    assert desk.to_caller == ("We froze 50,000 Tk" if owns else "We got your report")


@pytest.mark.parametrize(
    ("frozen", "busy", "minutes_left", "closes"),
    [
        (50_000, False, 11, True),  # all is safe: close while there is time
        (50_000, False, 13, False),  # a bank may still change its rule
        (50_000, True, 11, False),  # an answer is on its way
        (30_000, False, 11, False),  # the rest may still be saved
        (30_000, False, 4, True),
    ],
)
def test_a_safe_case_closes_earlier(frozen, busy, minutes_left, closes):
    freezer = SimpleNamespace(busy=busy, held={"FZ-1": None}, total_for_good=frozen)
    verdict = SimpleNamespace(matter="STOLEN", stolen_transfers=["TX-1"], confidence=95)
    work = TheftCase(
        desk=None,
        interview=SimpleNamespace(waiting_for=lambda _: False),
        records=None,
        freezer=freezer,
        messages=[],
        trail=SimpleNamespace(stolen=50_000),
        verdict=verdict,
    )
    ends = datetime(2027, 1, 2, 0, 15)
    assert work.finished(ends - timedelta(minutes=minutes_left), ends) is closes


def test_a_victim_is_never_told_to_use_frozen_money():
    for frozen, cash in [(50_000, 0), (30_000, 20_000), (0, 0)]:
        said = where_stolen_money_is(50_000, frozen, cash)
        assert "can't use it now" in said
        assert "right away" not in said
    assert "20,000 Tk was taken out as cash" in where_stolen_money_is(50_000, 30_000, 20_000)
    assert "50,000 Tk could not be frozen" in where_stolen_money_is(50_000, 0, 0)


def test_only_a_lifted_freeze_makes_money_usable():
    assert "right away" in where_released_money_is(1, 1)
    assert "right away" not in where_released_money_is(1, 2)
    assert "still frozen" in where_released_money_is(0, 1)


def test_a_letter_names_only_the_readers_own_accounts():
    text = "NB-4185 got TX-1719522 from BC-2950, and BC-2950থেকে"
    said = hide_other_accounts(text, ["NB-4185"], "another account")
    assert said == "NB-4185 got TX-1719522 from another account, and another accountথেকে"
