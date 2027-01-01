"""Phone numbers never reach our records or logs, and customers never read other people's accounts.

The same phone number always gets the same label, so two accounts that share a phone can still be
recognised.
"""

import hashlib
import hmac
import re
from functools import lru_cache
from typing import Any

from app.config import get_settings

# Latin or Bangla digits, with or without the country code, grouped in any way.
PHONE = re.compile(r"(?<![\w-])\(?(?:\+?[8৮]{2}[\s-]*)?[0০][\s-]*[1১](?:[\s()-]*[\dXx]){9}(?!\d)")
ACCOUNT = re.compile(r"(?<![\w-])(?:BC|DW|NB|OH|SK)-\d{4}(?!\d)")


def hide_other_accounts(text: str, own: list[str], instead: str) -> str:
    """A customer may read their own account numbers, and nobody else's."""
    return ACCOUNT.sub(lambda found: found.group() if found.group() in own else instead, text)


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
    kept = re.sub(r"[^\dX]", "", phone.upper())[-11:]
    digits = "".join(sign if sign == "X" else str(int(sign)) for sign in kept)
    secret = get_settings().city_key.encode() or b"local"
    return f"[phone {hmac.new(secret, digits.encode(), hashlib.sha256).hexdigest()[:8]}]"
