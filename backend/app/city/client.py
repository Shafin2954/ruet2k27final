"""The Byte City API: paced to its limit, retried when that is safe, with typed errors."""

import asyncio
import time
from collections import defaultdict
from typing import Any

import httpx

REQUESTS_PER_SECOND = 9  # the city allows 10; one is kept spare
MAX_ATTEMPTS = 6
OUTSIDE_RUNS = ""


class CityError(Exception):
    """The city refused a request. `code` is the fixed code from its answer."""

    def __init__(self, status: int, code: str, message: str, body: dict[str, Any]):
        super().__init__(f"{code}: {message}")
        self.status = status
        self.code = code
        self.body = body


class Pacer:
    """Spaces requests evenly, so that a burst never breaks the limit."""

    def __init__(self, per_second: float):
        self._gap = 1 / per_second
        self._next = 0.0
        self._lock = asyncio.Lock()

    async def wait(self) -> None:
        async with self._lock:
            now = time.monotonic()
            self._next = max(now, self._next) + self._gap
            delay = self._next - self._gap - now
        if delay > 0:
            await asyncio.sleep(delay)


class CityClient:
    def __init__(self, url: str, key: str, transport: httpx.AsyncBaseTransport | None = None):
        self.url = url.rstrip("/")
        self._http = httpx.AsyncClient(
            base_url=self.url,
            headers={"Authorization": f"Bearer {key}"},
            timeout=15,
            transport=transport,
        )
        self._pacers: dict[str, Pacer] = defaultdict(lambda: Pacer(REQUESTS_PER_SECOND))

    async def close(self) -> None:
        await self._http.aclose()

    async def get(self, run_id: str, path: str, **params: Any) -> dict[str, Any]:
        return (await self._send("GET", run_id, path, params=params)).json()

    async def post(
        self, run_id: str, path: str, body: dict[str, Any], idempotency_key: str | None = None
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else {}
        return (await self._send("POST", run_id, path, json=body, headers=headers)).json()

    async def file(self, run_id: str, url: str) -> bytes:
        """Download a file by the `url` the city gave, which already holds the whole path."""
        return (await self._send("GET", run_id, url, whole_path=True)).content

    async def documents(self) -> list[dict[str, Any]]:
        """Every bank document in force before a run."""
        documents: list[dict[str, Any]] = []
        path: str | None = "/v1/documents?limit=50"
        while path:
            page = (await self._send("GET", OUTSIDE_RUNS, path, whole_path=True)).json()
            documents += page["documents"]
            path = page["next"]
        return documents

    async def _send(
        self, method: str, run_id: str, path: str, whole_path: bool = False, **options: Any
    ) -> httpx.Response:
        """Send one request. Retries only failures where nothing happened in the city.

        A timeout is ambiguous, so it is raised for a POST: the caller must find out first.
        """
        url = path if whole_path else f"/v1/runs/{run_id}{path}"
        for attempt in range(1, MAX_ATTEMPTS + 1):
            await self._pacers[run_id].wait()
            try:
                response = await self._http.request(method, url, **options)
            except httpx.ConnectError as error:
                failure = CityError(0, "CITY_UNREACHABLE", str(error), {})
            except httpx.TransportError as error:
                failure = CityError(0, "BANK_TIMEOUT", f"No answer: {error!r}", {})
                if method != "GET":
                    raise failure from error
            else:
                if response.is_success:
                    return response
                failure = _error_from(response)
                if not _is_safe_to_retry(method, failure):
                    raise failure
            if attempt < MAX_ATTEMPTS:
                await asyncio.sleep(min(0.5 * attempt, 2))
        raise failure


def _is_safe_to_retry(method: str, failure: CityError) -> bool:
    if failure.code in ("SLOW_DOWN", "BANK_UNAVAILABLE"):
        return True
    return method == "GET" and failure.status >= 500


def _error_from(response: httpx.Response) -> CityError:
    try:
        body = response.json()
    except ValueError:
        body = {}
    if not isinstance(body, dict):
        body = {}
    return CityError(
        response.status_code,
        body.get("error", f"HTTP_{response.status_code}"),
        body.get("message", response.text[:200]),
        body,
    )
