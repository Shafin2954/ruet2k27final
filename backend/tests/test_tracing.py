"""Stolen money is followed to where it is now, and bystanders stay out of the trail."""

from app.cases.tracing import CASH, follow


def paid(ref, at, sender, to, amount):
    return {
        "ref": ref,
        "at": at,
        "from_account": sender,
        "to_account": to,
        "to_bank": "X",
        "amount": amount,
    }


def out(ref, at, other, amount):
    bank = CASH if other == CASH else "X"
    return {
        "ref": ref,
        "at": at,
        "dir": "OUT",
        "other": other,
        "other_bank": bank,
        "amount": amount,
    }


THEFT = paid("T1", "23:00", "victim", "mule", 50_000)


def test_money_that_stays_is_still_there():
    trail = follow([THEFT], {"mule": []})
    assert trail.holdings["mule"].still_there == 50_000


def test_money_is_followed_through_a_split_and_to_cash():
    books = {
        "mule": [out("T2", "23:03", "second", 30_000), out("T3", "23:04", "third", 20_000)],
        "second": [out("T4", "23:30", CASH, 30_000)],
        "third": [],
    }
    trail = follow([THEFT], books)
    assert trail.cashed_out == 30_000
    assert trail.holdings["third"].still_there == 20_000
    assert trail.holdings["mule"].still_there == 0


def test_payments_from_before_the_theft_and_snacks_are_not_stolen():
    books = {"mule": [out("T0", "22:00", "friend", 40_000), out("T2", "23:05", "shop", 200)]}
    trail = follow([THEFT], books)
    assert set(trail.holdings) == {"mule"}


def test_money_split_into_many_small_parts_is_followed():
    parts = [out(f"T{n}", f"23:{n}", f"helper{n}", 2_000) for n in range(10, 35)]
    trail = follow([THEFT], {"mule": parts})
    assert trail.holdings["mule"].still_there == 0
    assert len(trail.missing) == 25


def test_a_few_small_payments_are_daily_life():
    parts = [out(f"T{n}", f"23:{n}", f"shop{n}", 2_000) for n in range(10, 14)]
    trail = follow([THEFT], {"mule": parts})
    assert set(trail.holdings) == {"mule"}


def test_only_the_stolen_part_of_a_bigger_payment_counts():
    trail = follow([THEFT], {"mule": [out("T2", "23:05", "second", 70_000)], "second": []})
    assert trail.holdings["second"].received == 50_000


def test_two_thefts_that_meet_in_one_account_add_up():
    other = paid("T9", "23:01", "victim", "other", 10_000)
    books = {
        "mule": [out("T2", "23:03", "end", 50_000)],
        "other": [out("T8", "23:04", "end", 10_000)],
        "end": [],
    }
    assert follow([THEFT, other], books).holdings["end"].still_there == 60_000


def test_money_that_goes_round_in_a_circle_ends():
    books = {
        "mule": [out("T2", "23:03", "second", 50_000)],
        "second": [out("T3", "23:04", "mule", 50_000)],
    }
    assert follow([THEFT], books).holdings["mule"].still_there == 50_000


def test_accounts_we_still_need_are_listed():
    assert follow([THEFT], {}).missing == {"mule"}


def test_frozen_money_has_not_left_when_the_thief_takes_out_their_own():
    books = {"mule": [out("T2", "23:03", CASH, 20_000), out("T3", "23:50", CASH, 30_000)]}
    trail = follow([THEFT], books, frozen={"mule": 30_000})
    assert (trail.cashed_out, trail.holdings["mule"].still_there) == (20_000, 30_000)
    assert [hop.amount for hop in trail.hops] == [50_000, 20_000]


def test_frozen_money_is_not_chased_into_the_next_account():
    books = {"mule": [out("T2", "23:50", "friend", 50_000)], "friend": []}
    assert "friend" not in follow([THEFT], books, frozen={"mule": 50_000}).holdings
