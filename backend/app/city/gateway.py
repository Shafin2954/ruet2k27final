"""The one city client of this process, and the check that a run is still ours to act in."""

from app.city.client import CityClient, CityError
from app.config import get_settings
from app.store.database import transaction
from app.store.models import Run

_client: CityClient | None = None


def open_gateway() -> CityClient:
    global _client
    settings = get_settings()
    _client = CityClient(settings.city_url, settings.city_key)
    return _client


async def close_gateway() -> None:
    if _client is not None:
        await _client.close()


def city() -> CityClient:
    if _client is None:
        raise RuntimeError("The city client is not open yet")
    return _client


async def city_for(run_pk: int) -> CityClient:
    """The client, unless the run has ended. An old `R-1` must never act in a new `R-1`."""
    async with transaction() as session:
        run = await session.get_one(Run, run_pk)
    if run.status == "ENDED" or run.server != city().url:
        raise CityError(409, "RUN_FINISHED", "This run is over for us", {})
    return city()
