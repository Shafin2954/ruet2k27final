"""Phone numbers never reach our records or logs. The same number always gets the same label,
so two accounts that share a phone can still be recognised."""

import hashlib
import hmac
import re
from functools import lru_cache
from typing import Any

from app.config import get_settings

PHONE = re.compile(r"(?<![\w-])(?:\+?88)?01[\dXx]{3}[- ]?\d{3}[- ]?\d{3}(?!\d)")


def hide_phones(value: Any) -> Any:
    """A copy of any JSON value with every phone number replaced by a label."""
    if isinstance(value, str):
        return PHONE.sub(lambda match: _label(match.group()), value)
    if isinstance(value, dict):
        return {key: hide_phones(item) for key, item in value.items()}
    if isinstance(value, list):
        return [hide_phones(item) for item in value]
    return value


@lru_cache(maxsize=4096)
def _label(phone: str) -> str:
    digits = re.sub(r"[^\dX]", "", phone.upper())[-11:]
    secret = get_settings().city_key.encode() or b"local"
    return f"[phone {hmac.new(secret, digits.encode(), hashlib.sha256).hexdigest()[:8]}]"
