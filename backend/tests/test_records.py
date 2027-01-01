"""The AI sees the newest payments, so code counts the regular ones over the whole history."""

from app.cases.records import regular_payers


def paid(at, other, amount, memo=""):
    return {"dir": "IN", "at": at, "other": other, "amount": amount, "memo": memo}


def test_an_old_salary_is_still_counted():
    salary = [paid(f"2026-0{month}-03", "boss", 16_000, "salary") for month in (7, 8, 9)]
    small = [paid(f"2026-12-{day}", f"friend{day}", 500) for day in range(10, 31)]
    assert regular_payers([*small, *salary]) == [
        {
            "payer": "boss",
            "times": 3,
            "amounts": [16_000],
            "first": "2026-07-03",
            "last": "2026-09-03",
            "memos": ["salary"],
        }
    ]
