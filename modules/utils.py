from datetime import UTC, date, datetime, timedelta

from modules.constants import TIMEZONE


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def local_day_bounds_utc(day: date) -> tuple[str, str]:
    """A local calendar day as [start, end) ISO UTC strings, matching how events are stored."""
    start = datetime.combine(day, datetime.min.time(), tzinfo=TIMEZONE)
    end = start + timedelta(days=1)
    return (
        start.astimezone(UTC).isoformat(timespec="seconds"),
        end.astimezone(UTC).isoformat(timespec="seconds"),
    )


def yesterday() -> date:
    return datetime.now(TIMEZONE).date() - timedelta(days=1)


def today() -> date:
    return datetime.now(TIMEZONE).date()
