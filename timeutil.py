"""timeutil.py - one place for all time handling.

Principles
----------
1. Never use naive datetimes.
2. Store/compare in UTC, display in Danish local time (Europe/Copenhagen).
3. Serialize as ISO 8601 with a fixed precision.
4. Make "now" injectable so tests are reproducible.

Requires Python 3.11+ (for 'Z' support in fromisoformat).
On Windows / slim Docker images: pip install tzdata
"""
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

COPENHAGEN_TZ = ZoneInfo("Europe/Copenhagen")


# --------------------------------------------------------------------------
# Basics
# --------------------------------------------------------------------------
def now_utc() -> datetime:
    """Current time, timezone-aware, in UTC (e.g. 2026-12-08 12:25:08.675020+00:00)."""
    return datetime.now(timezone.utc)


def to_iso(dt: datetime) -> str:
    """Serialize an aware datetime as ISO 8601 (seconds precision), e.g. 2026-12-08 12:32:21.403050+00:00 -> '2026-12-08T12:32:21+00:00'."""
    if dt.tzinfo is None:
        raise ValueError("Refusing to serialize a naive datetime")
    return dt.isoformat(timespec="seconds")


def from_iso(s: str) -> datetime:
    """Parse ISO 8601. Result is always timezone-aware. e.g. '2026-12-08T12:25:08+00:00' -> '2026-12-08 12:25:08+00:00'"""
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        raise ValueError(f"Naive timestamp, timezone required: {s!r}")
    return dt


def to_utc(dt: datetime) -> datetime:
    """Convert an aware datetime to UTC. e.g. 2026-12-08 13:44:09.077167+01:00 -> 2026-12-08 12:44:09.077167+00:00"""
    if dt.tzinfo is None:
        raise ValueError("Naive datetime, cannot convert")
    return dt.astimezone(timezone.utc)


def to_local(dt: datetime) -> datetime:
    """Convert an aware datetime to Danish local time (CET/CEST automatic). e.g. 2026-12-08 12:37:04.444146+00:00 -> 2026-12-08 13:37:04.444697+01:00"""
    if dt.tzinfo is None:
        raise ValueError("Naive datetime, cannot convert")
    return dt.astimezone(COPENHAGEN_TZ)


# --------------------------------------------------------------------------
# Parsing external input
# --------------------------------------------------------------------------
def parse_api_time(s: str) -> datetime:
    """Full ISO 8601 string WITH offset -> UTC. e.g. '2026-11-23T13:06:00+01:00' -> 2026-11-23 12:06:00+00:00"""
    return to_utc(from_iso(s))


def parse_api_time_or_none(s: str | None) -> datetime | None:
    """Same as parse_api_time, but tolerates missing values."""
    return parse_api_time(s) if s else None


def local_datetime_to_utc(day: date | str, hhmm: str, *, fold: int = 0) -> datetime:
    """Danish local date + clock time (e.g. '2026-12-01', '11:57') -> UTC.

    `day` may be a date object or an ISO date string 'YYYY-MM-DD'.
    `hhmm` accepts 'HH:MM' and 'HH:MM:SS'.

    DST edge cases:
    - Nonexistent local time (spring-forward gap, e.g. 02:30 on the last
      Sunday of March): raises ValueError.
    - Ambiguous local time (autumn repeat, e.g. 02:30 on the last Sunday of
      October): fold=0 -> first occurrence (CEST), fold=1 -> second (CET).
    """
    if isinstance(day, str):
        day = date.fromisoformat(day.strip())
    t = time.fromisoformat(hhmm.strip())
    naive = datetime.combine(day, t)

    local = naive.replace(tzinfo=COPENHAGEN_TZ, fold=fold)
    # Round-trip through UTC: if the wall-clock time changes, it didn't exist.
    if to_utc(local).astimezone(COPENHAGEN_TZ).replace(tzinfo=None) != naive:
        raise ValueError(f"{naive.isoformat()} does not exist in Europe/Copenhagen (DST gap)")
    return to_utc(local)


# --------------------------------------------------------------------------
# Self-test: python timeutil.py
# --------------------------------------------------------------------------
if __name__ == "__main__":
    # 1. API string with offset
    a = parse_api_time("2026-11-23T13:06:00+01:00")
    assert to_iso(a) == "2026-11-23T12:06:00+00:00"
    assert to_iso(to_local(a)) == "2026-11-23T13:06:00+01:00"

    # 2. DST boundary: 01:59+01:00 -> 03:01+02:00 is 2 minutes, not 62
    before = parse_api_time("2026-03-29T01:59:00+01:00")
    after = parse_api_time("2026-03-29T03:01:00+02:00")
    assert (after - before).total_seconds() == 120

    # 3. Ticket '11:57' on a winter date (UTC+1)
    assert to_iso(local_datetime_to_utc("2026-12-01", "11:57")) == "2026-12-01T10:57:00+00:00"

    # 4. Same clock time on a summer date (UTC+2), date object input
    assert to_iso(local_datetime_to_utc(date(2026, 7, 1), "11:57")) == "2026-07-01T09:57:00+00:00"

    # 5. Just after local midnight: date is the local date, not the UTC date
    assert to_iso(local_datetime_to_utc("2026-12-02", "00:10")) == "2026-12-01T23:10:00+00:00"

    # 6. DST: gap raises, ambiguous hour resolved via fold
    try:
        local_datetime_to_utc("2026-03-29", "02:30")
    except ValueError:
        pass
    else:
        raise AssertionError("nonexistent time was accepted")
    assert to_iso(local_datetime_to_utc("2026-10-25", "02:30", fold=0)) == "2026-10-25T00:30:00+00:00"
    assert to_iso(local_datetime_to_utc("2026-10-25", "02:30", fold=1)) == "2026-10-25T01:30:00+00:00"

    # 7. Naive input is rejected
    for bad in (lambda: to_iso(datetime(2026, 1, 1)), lambda: from_iso("2026-01-01T10:00")):
        try:
            bad()
        except ValueError:
            pass
        else:
            raise AssertionError("naive datetime was accepted")

    print("All checks passed.")