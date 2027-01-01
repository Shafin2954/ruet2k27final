"""Signs of an innocent receiver, which code checks whatever the AI says."""

import pytest

from app.cases.signals import reasons_not_to_freeze


@pytest.mark.parametrize(
    ("dealings", "protected"),
    [
        ([], False),
        ([{"amount": 500}], False),  # a scam can start with a small payment
        ([{"amount": 10_000}, {"amount": 2_000}], True),
        ([{"note": "the bank says they had transfers before"}], True),
    ],
)
def test_only_comparable_dealings_excuse_a_receiver(dealings, protected):
    signals = {
        "earlier_dealings_with_sender": dealings,
        "received_money_in_question": 50_000,
        "best_month_income": None,
        "type": "PERSONAL",
        "active_earlier_months": 0,
        "cashed_out": 0,
    }
    assert bool(reasons_not_to_freeze(signals, paid_by_victim=True)) is protected
