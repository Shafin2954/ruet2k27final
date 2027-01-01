"""City time. One city minute lasts a fixed number of real seconds, and the clock never waits."""

from datetime import UTC, datetime, timedelta

from app.store.models import Run


def parse(city_time: str) -> datetime:
    return datetime.fromisoformat(city_time)


def city_now(run: Run) -> datetime | None:
    """The time in the city now, or None before its clock has started."""
    if not (run.city_start and run.clock_started_at and run.seconds_per_minute):
        return None
    started = run.clock_started_at
    if started.tzinfo is None:  # SQLite drops the zone
        started = started.replace(tzinfo=UTC)
    minutes = (datetime.now(UTC) - started).total_seconds() / run.seconds_per_minute
    return parse(run.city_start) + timedelta(minutes=minutes)


def real_seconds(run: Run, minutes: float) -> float:
    """How long a number of city minutes takes for us."""
    return minutes * (run.seconds_per_minute or 9)
