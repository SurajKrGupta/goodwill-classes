"""Time helpers in one place so tests can patch them."""
from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def utcnow() -> datetime:
    """Naive UTC, which is what SQLite and Postgres 'timestamp' columns hold."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def today() -> date:
    return datetime.now(IST).date()
