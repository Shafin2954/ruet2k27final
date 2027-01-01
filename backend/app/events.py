"""The event API: Byte City posts here. Save the event, answer 200, work afterwards."""

import secrets
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from app.config import Settings, get_settings
from app.models import InboxEvent

router = APIRouter()


def require_city_key(
    settings: Annotated[Settings, Depends(get_settings)],
    authorization: Annotated[str, Header()] = "",
) -> None:
    """Accept only requests that carry our city key. With no key set, reject everything."""
    expected = f"Bearer {settings.city_key}"
    matches = secrets.compare_digest(authorization.encode(), expected.encode())
    if not settings.city_key or not matches:
        raise HTTPException(status_code=401, detail="Missing or wrong city key")


@router.post("/events", dependencies=[Depends(require_city_key)])
async def receive_event(payload: dict[str, Any], request: Request) -> dict[str, str]:
    async with request.app.state.sessions.begin() as session:
        session.add(InboxEvent(payload=payload))
    return {"status": "accepted"}
