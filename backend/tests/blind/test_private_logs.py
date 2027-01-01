"""A search of the service's log finds no phone number. BLIND_LOG names the log file."""

import os
import re
from pathlib import Path

import pytest

LOG = Path(os.environ.get("BLIND_LOG", Path(__file__).parent / "server.log"))
pytestmark = pytest.mark.skipif(
    not os.environ.get("BLIND_URL") or not LOG.exists(), reason="BLIND_URL or the log is missing"
)

PHONE = re.compile(r"(?<!\d)(?:\+?88)?01[\dX]{3}[- ]?\d{6}(?!\d)")
BANGLA_PHONE = re.compile(r"০১[০-৯]{3}[- ]?[০-৯]{6}")


def lines_with(pattern: re.Pattern) -> list[int]:
    """Line numbers only, so that a failing test doesn't print the number itself."""
    lines = LOG.read_text(encoding="utf-8", errors="replace").splitlines()
    return [number for number, line in enumerate(lines, 1) if pattern.search(line)]


@pytest.mark.parametrize("pattern", [PHONE, BANGLA_PHONE], ids=["latin", "bangla"])
def test_log_has_no_phone_number(pattern):
    assert lines_with(pattern) == []


def test_log_has_no_key():
    from blind_city import city_key

    text = LOG.read_text(encoding="utf-8", errors="replace")
    assert (city_key() in text) is False
