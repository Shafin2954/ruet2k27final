"""Facts about an account, worked out from its records. No single fact proves anything
(City Notice 3), so they are only the input for a judgement, and for the vetoes that protect
innocent people.
"""

from datetime import datetime, timedelta
from statistics import median
from typing import Any

from app.cases.tracing import CASH, Holding

TRADERS = {"BUSINESS", "AGENT", "MERCHANT"}
TONIGHT = timedelta(hours=8)
WORTH_COUNTING = 1000  # Taka: smaller payments are daily life
COMPARABLE = 0.2  # scams often start with small payments that build trust


def account_signals(
    holding: Holding,
    account: dict[str, Any],
    book: list[dict[str, Any]],
    shared_phone_with: list[str],
) -> dict[str, Any]:
    """What the records say about an account that received the money in question."""
    arrived = datetime.fromisoformat(holding.first_in)
    earlier = [t for t in book if datetime.fromisoformat(t["at"]) < arrived - TONIGHT]
    tonight = [t for t in book if datetime.fromisoformat(t["at"]) >= arrived - TONIGHT]
    months = [month for month in account["monthly"] if month["month"] < holding.first_in[:7]]
    return {
        "account_id": holding.account_id,
        "bank": holding.bank,
        "type": account["type"],
        "opened": account["opened"],
        "records": "full" if account["view"] == "FULL" else "basic facts only",
        "received_money_in_question": holding.received,
        "passed_on": holding.passed_on,
        "cashed_out": holding.cashed_out,
        "still_there": holding.still_there,
        "minutes_until_money_last_left": _minutes(holding.first_in, holding.last_out),
        "usual_monthly_income": int(median(m["in"] for m in months)) if months else None,
        "best_month_income": max((m["in"] for m in months), default=None),
        "active_earlier_months": sum(month["count"] >= 3 for month in months),
        "largest_earlier_payment_in": max(
            (t["amount"] for t in earlier if t["dir"] == "IN"), default=None
        ),
        "earlier_dealings_with_sender": _dealings(holding, account, book, earlier),
        "first_time_payers_tonight": _strangers(tonight, earlier),
        "regular_partners": _regular_partners(earlier),
        "sim_changed_hours_before": _hours_since_sim_change(account, arrived),
        "shares_phone_with": shared_phone_with,
    }


def reasons_not_to_freeze(signals: dict[str, Any], paid_by_victim: bool) -> list[str]:
    """Signs of an innocent receiver. Code checks these, whatever the AI says.

    Earlier dealings excuse only someone whom the victim knows: thieves know each other too.
    """
    reasons = []
    if paid_by_victim and _dealt_like_this_before(signals):
        reasons.append("The sender and this account had dealings before")
    best = signals["best_month_income"] or 0
    if (
        signals["type"] in TRADERS
        and signals["active_earlier_months"] >= 4
        and signals["received_money_in_question"] <= best * 1.5
        and not signals["cashed_out"]
    ):
        reasons.append("An established business, and the amount is normal for it")
    return reasons


def _dealt_like_this_before(signals: dict[str, Any]) -> bool:
    """Earlier dealings of a comparable size. A bank that hides the amounts is believed."""
    dealings = signals["earlier_dealings_with_sender"]
    if any("amount" not in dealing for dealing in dealings):
        return True
    total = sum(dealing["amount"] for dealing in dealings)
    return total > 0 and total >= COMPARABLE * signals["received_money_in_question"]


def _minutes(start: str, end: str | None) -> int | None:
    if end is None:
        return None
    return int((datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds() // 60)


def _dealings(
    holding: Holding, account: dict[str, Any], book: list[dict], earlier: list[dict]
) -> list[dict[str, Any]]:
    if account["view"] != "FULL":
        known = [t for t in book if t["ref"] in holding.refs and t.get("dealt_before")]
        return [{"note": "the bank says they had transfers before"}] if known else []
    return [
        {"at": t["at"][:10], "direction": t["dir"], "amount": t["amount"], "memo": t["memo"]}
        for t in earlier
        if t["other"] in holding.senders and t["other"] != CASH
    ][:6]


def _strangers(tonight: list[dict[str, Any]], earlier: list[dict[str, Any]]) -> int:
    known = {t.get("other") for t in earlier}
    return len(
        {
            t.get("other") or t["ref"]
            for t in tonight
            if t["dir"] == "IN"
            and t["amount"] >= WORTH_COUNTING
            and t["other_bank"] != CASH
            and not t.get("dealt_before")
            and (t.get("other") is None or t["other"] not in known)
        }
    )


def _regular_partners(earlier: list[dict[str, Any]]) -> int:
    months: dict[str, set[str]] = {}
    for transfer in earlier:
        other = transfer.get("other")
        if other and other != CASH:
            months.setdefault(other, set()).add(transfer["at"][:7])
    return sum(len(seen) >= 3 for seen in months.values())


def _hours_since_sim_change(account: dict[str, Any], moment: datetime) -> int | None:
    changed = account.get("sim_changed")
    if not changed:
        return None
    return int((moment - datetime.fromisoformat(changed)).total_seconds() // 3600)
