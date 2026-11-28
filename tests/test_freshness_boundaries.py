"""Preserve serving eligibility through the shared classifier integration."""

from datetime import timedelta, timezone

import pytest

from jobcompass.search import current_job


@pytest.mark.parametrize("age,expected", [
    (timedelta(0), True),
    (timedelta(minutes=10) - timedelta(microseconds=1), True),
    (timedelta(minutes=10), False),
    (timedelta(minutes=11), False),
    (timedelta(seconds=-1), False),
])
def test_verification_ttl_boundaries(now, age, expected):
    row = {"status": "open", "is_active": True, "status_checked_at": (now - age).isoformat()}
    assert current_job(row, now) is expected


@pytest.mark.parametrize("checked", [None, "", "bad", 123, "2026-11-17T00:00:00"])
def test_invalid_or_missing_verification_never_served(now, checked):
    assert not current_job({"status": "open", "is_active": True, "status_checked_at": checked}, now)


def test_equivalent_timezone_offsets_and_exact_expiry(now):
    row = {"status": "open", "is_active": True,
           "status_checked_at": now.astimezone(timezone(timedelta(hours=5, minutes=30))).isoformat()}
    assert current_job(row, now)
    row["expires_at"] = now.isoformat()
    assert not current_job(row, now)
