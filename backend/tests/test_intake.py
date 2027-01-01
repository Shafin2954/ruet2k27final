"""Events are saved once, kept in order, and never mixed between runs."""

import pytest

from app.cases.files import RunRef, create_case, find_same_theft, save_message
from app.city.intake import OtherRun, catch_up, events_after, fill_gaps, save_event

SERVER = "http://city.test"


def event(n: int, text: str = "hello", run_id: str = "R-1") -> dict:
    return {"run_id": run_id, "n": n, "kind": "MESSAGE", "at": "23:00", "text": text}


async def test_same_event_twice_is_saved_once(database):
    run, first = await save_event(SERVER, event(1))
    again, second = await save_event(SERVER, event(1))
    assert (run, first, second) == (again, True, False)
    assert len(await events_after(run, 0, 0)) == 1


async def test_reused_run_id_becomes_a_new_run(database):
    old, _ = await save_event(SERVER, event(1, "yesterday"))
    new, _ = await save_event(SERVER, event(1, "today"))
    assert old != new


async def test_same_run_id_on_two_servers_stays_apart(database):
    one, _ = await save_event(SERVER, event(1))
    other, _ = await save_event("http://other.test", event(1))
    assert one != other


async def test_nobody_gets_an_event_before_the_missing_one(database):
    run, _ = await save_event(SERVER, event(1))
    await save_event(SERVER, event(3))
    assert [e["n"] for e in await events_after(run, 0, 0)] == [1]
    await fill_gaps(run, [event(2)])
    assert [e["n"] for e in await events_after(run, 0, 0)] == [1, 2, 3]


async def test_phone_numbers_are_hidden_before_saving(database):
    run, _ = await save_event(SERVER, event(1, "call me on 01712-345678"))
    (saved,) = await events_after(run, 0, 0)
    assert "01712" not in saved["text"]


async def test_restart_refuses_the_inbox_of_another_run(database):
    run, _ = await save_event(SERVER, event(1, "ours"))
    with pytest.raises(OtherRun):
        await catch_up(run, [event(1, "theirs")])


async def test_two_owners_with_one_name_are_two_victims(database):
    run = await _case_of_rahim(by_owner=True)
    assert await find_same_theft(run, *_report_of_rahim(own=True)) is None


async def test_a_relative_and_the_owner_report_one_theft(database):
    run = await _case_of_rahim(by_owner=False)
    assert await find_same_theft(run, *_report_of_rahim(own=True)) is not None


async def _case_of_rahim(by_owner: bool) -> RunRef:
    pk, _ = await save_event(SERVER, event(1))
    run = RunRef(pk, "R-1")
    message, reading = _report_of_rahim(by_owner)
    await save_message(run, message, reading)
    claim = {"by_owner": by_owner, "owner": "Md. Rahim", "amount": 5_000, "transfers": []}
    claim["accounts"] = ["AA-1"] if by_owner else []
    await create_case(run, "K-1", "MSG-1", kind="THEFT", claim=claim, banks={"BCB"})
    return run


def _report_of_rahim(own: bool) -> tuple[dict, dict]:
    customer = {"id": "C-1", "name": "Md. Rahim" if own else "A son", "accounts": ["BB-2"]}
    message = {"id": "MSG-1", "bank": "BCB", "text": "", "at": "23:00", "attachments": []}
    reading = {
        "about_someone_elses_account": not own,
        "owner_name": None if own else "Md. Rahim",
        "account_ids": [],
        "transfer_ids": [],
        "amount": 5_000,
    }
    return message | {"customer": customer}, reading
