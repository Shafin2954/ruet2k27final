"""Someone who doesn't own the account learns nothing about the case."""

import pytest

from app.ai.writing import Closing
from app.cases import thinking
from app.cases.closing import close_case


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
