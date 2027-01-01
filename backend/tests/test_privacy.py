"""Phone numbers in every form that people write them."""

import pytest

from app.privacy import _label, hide_phones


@pytest.fixture(autouse=True)
def fresh_labels():
    """Other tests use another key, and labels are remembered."""
    _label.cache_clear()


@pytest.mark.parametrize(
    "phone",
    ["01712345678", "+8801712345678", "০১৭১২৩৪৫৬৭৮", "০১৭১২-৩৪৫৬৭৮", "0171-2345678"]
    + ["0171 234 5678", "+880 1712-345678", "(01712)345678", "01712-345 678"],
)
def test_the_same_phone_gets_the_same_label(phone):
    assert hide_phones(f"Call {phone} now") == hide_phones("Call 01712345678 now")
    assert "phone " in hide_phones(phone)


@pytest.mark.parametrize(
    "text",
    ["TX-01712345678", "2027-01-01T23:05:00+06:00", "01-01-2027 10:30", "50,000 Tk", "BC-0171"]
    + ["1234567890123", "৫০,০০০ টাকা"],
)
def test_ids_dates_and_amounts_stay(text):
    assert hide_phones(text) == text
