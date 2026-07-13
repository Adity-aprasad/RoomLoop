from datetime import datetime, timedelta
from typing import List, Tuple, Optional
from sqlalchemy.orm import Session
from app.models import Booking

# Guardrail: a weekly series may not exceed this many instances. 366 covers
# "every weekday for a full year" comfortably while stopping a typo like
# repeat_until="3000-01-01" from generating millions of rows up front.
MAX_SERIES_INSTANCES = 366


def parse_naive_iso(value: str, field: str = "timestamp") -> datetime:
    """
    Parse a naive local ISO string ("YYYY-MM-DDTHH:MM:SS") and reject anything
    carrying a UTC offset. C1 requires naive local timestamps; accepting an
    offset here would silently poison the reporting job downstream. Raises
    ValueError with a caller-friendly message on bad input.
    """
    try:
        dt = datetime.fromisoformat(value)
    except (ValueError, TypeError):
        raise ValueError(
            f"{field} must be a naive local ISO datetime like "
            f"'2026-07-02T09:00:00' (got {value!r})"
        )
    if dt.tzinfo is not None:
        raise ValueError(
            f"{field} must not include a timezone offset (got {value!r}); "
            f"timestamps are stored as naive local wall-clock time"
        )
    return dt


def to_canonical(dt: datetime) -> str:
    """
    Render a datetime to the one canonical, fixed-width form the whole system
    stores and compares: 'YYYY-MM-DDTHH:MM:SS', no microseconds. Fixing the
    format is what makes lexicographic string comparison in check_conflict
    equivalent to chronological comparison.
    """
    return dt.replace(microsecond=0).isoformat()


def check_conflict(db: Session, room_id: int, start_time: str, end_time: str) -> Optional[Booking]:
    """
    Checks if a given time slot conflicts with existing active bookings in the same room.
    Uses half-open interval overlap: a_start < b_end and a_end > b_start, so
    back-to-back bookings (one ends 10:00, the next starts 10:00) do not clash (R4).

    String comparison is correct here *only* because every stored timestamp is
    normalized to the fixed-width canonical form via to_canonical() before it
    ever reaches the database.
    """
    return db.query(Booking).filter(
        Booking.room_id == room_id,
        Booking.status == 'active',
        Booking.start_time < end_time,
        Booking.end_time > start_time
    ).first()


def generate_weekly_instances(start: str, end: str, repeat_until: str) -> List[Tuple[str, str]]:
    """
    Generate recurring instances using naive datetime arithmetic to avoid DST bugs (R3).
    Expects naive ISO strings: 'YYYY-MM-DDTHH:MM:SS'.
    Returns a list of (start_time_iso, end_time_iso) in canonical form.

    Adding timedelta(weeks=1) to a naive datetime keeps the wall-clock time
    identical across DST boundaries -- the exact fix for the Denver "hour off"
    bug, which came from doing this arithmetic in absolute (UTC) time.
    """
    start_dt = parse_naive_iso(start, "start_time")
    end_dt = parse_naive_iso(end, "end_time")
    repeat_until_dt = parse_naive_iso(repeat_until, "repeat_until")

    if end_dt <= start_dt:
        raise ValueError("end_time must be after start_time")
    if repeat_until_dt.date() < start_dt.date():
        raise ValueError("repeat_until must be on or after the start date")

    duration = end_dt - start_dt
    current_start = start_dt

    instances: List[Tuple[str, str]] = []
    while current_start.date() <= repeat_until_dt.date():
        current_end = current_start + duration
        instances.append((to_canonical(current_start), to_canonical(current_end)))
        if len(instances) > MAX_SERIES_INSTANCES:
            raise ValueError(
                f"series would generate more than {MAX_SERIES_INSTANCES} instances; "
                f"shorten repeat_until"
            )
        current_start += timedelta(weeks=1)

    return instances
