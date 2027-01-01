"""Events are saved once, kept in order, and never mixed between runs."""

import pytest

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
