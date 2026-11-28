"""Pure, shared freshness decisions using an explicit timezone-aware clock."""

from datetime import datetime, timedelta

STATUS_TTL = timedelta(minutes=10)
STATES = ("current", "expired", "inactive", "unverified", "invalid_timestamp")


def _timestamp(value):
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Timestamp must include a timezone")
    return parsed


def _check_now(now):
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be a timezone-aware datetime")


def status_check_is_recent(value, now):
    """Recent checks include known closures and failures, preventing repeat polling."""
    _check_now(now)
    try:
        return timedelta(0) <= now - _timestamp(value) < STATUS_TTL
    except (ValueError, TypeError):
        return False


def classify_job_freshness(row, now):
    """Classify without mutating source flags or treating stale data as closed.

    Invalid supplied timestamps take precedence; missing verification is unknown.
    Known expiry precedes closure. Only active/open/recently checked jobs qualify.
    """
    _check_now(now)
    try:
        checked = _timestamp(row["status_checked_at"]) if row.get("status_checked_at") is not None else None
        expires = _timestamp(row["expires_at"]) if row.get("expires_at") is not None else None
    except (ValueError, TypeError):
        return "invalid_timestamp"
    if expires is not None and expires <= now:
        return "expired"
    status = row.get("status")
    if status in {"closed", "missing_from_feed"} or (status == "open" and row.get("is_active") is False):
        return "inactive"
    if (status == "open" and row.get("is_active") is True and checked is not None
            and timedelta(0) <= now - checked < STATUS_TTL):
        return "current"
    return "unverified"


def freshness_counts(records, now):
    _check_now(now)
    counts = dict.fromkeys(STATES, 0)
    for row in records:
        counts[classify_job_freshness(row, now)] += 1
    return counts
