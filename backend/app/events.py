"""The event API: Byte City posts here. Save the event, answer 200, work afterwards."""

import secrets
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, ConfigDict

from app.config import Settings, get_settings
from app.engine import handle_event

router = APIRouter()


class Event(BaseModel):
    """What every event has. The rest depends on its kind."""

    model_config = ConfigDict(extra="allow")

    run_id: str
    n: int
    kind: str
    at: str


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
async def receive_event(event: Event) -> dict[str, str]:
    if event.kind != "CONNECTION_CHECK":  # only a test of our address, outside any run
        payload: dict[str, Any] = event.model_dump()
        await handle_event(payload)
    return {"status": "accepted"}
