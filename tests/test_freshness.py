"""Deterministic shared-classifier contracts. Codex implemented after user delegation."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone

import pytest

from jobcompass.freshness import classify_job_freshness

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
BASE = {"status": "open", "is_active": True, "status_checked_at": NOW.isoformat()}


@pytest.mark.parametrize("changes,expected", [
    ({}, "current"),
    ({"status_checked_at": (NOW - timedelta(minutes=10) + timedelta(microseconds=1)).isoformat()}, "current"),
    ({"status_checked_at": (NOW - timedelta(minutes=10)).isoformat()}, "unverified"),
    ({"status_checked_at": (NOW - timedelta(days=1)).isoformat()}, "unverified"),
    ({"status_checked_at": (NOW + timedelta(seconds=1)).isoformat()}, "unverified"),
    ({"status_checked_at": NOW.astimezone(timezone(timedelta(hours=5, minutes=30))).isoformat()}, "current"),
    ({"status_checked_at": None}, "unverified"),
    ({"status_checked_at": ""}, "invalid_timestamp"),
    ({"status_checked_at": "bad"}, "invalid_timestamp"),
    ({"status_checked_at": 123}, "invalid_timestamp"),
    ({"status_checked_at": NOW.replace(tzinfo=None).isoformat()}, "invalid_timestamp"),
    ({"expires_at": None}, "current"),
    ({"expires_at": ""}, "invalid_timestamp"),
    ({"expires_at": "bad"}, "invalid_timestamp"),
    ({"expires_at": NOW.replace(tzinfo=None).isoformat()}, "invalid_timestamp"),
    ({"expires_at": NOW.isoformat()}, "expired"),
    ({"expires_at": (NOW - timedelta(seconds=1)).isoformat()}, "expired"),
    ({"status": "closed", "is_active": False}, "inactive"),
    ({"status": "missing_from_feed", "is_active": False}, "inactive"),
    ({"is_active": False}, "inactive"),
    ({"status": "unverified", "is_active": False}, "unverified"),
    ({"status": "expired", "is_active": False}, "unverified"),
    ({"status": "closed", "status_checked_at": "bad"}, "invalid_timestamp"),
])
def test_classification(changes, expected):
    row = {**BASE, **changes}
    before = deepcopy(row)
    assert classify_job_freshness(row, NOW) == expected
    assert row == before


def test_missing_verification():
    assert classify_job_freshness({"status": "open", "is_active": True}, NOW) == "unverified"


def test_naive_reference_rejected():
    with pytest.raises(ValueError):
        classify_job_freshness(BASE, NOW.replace(tzinfo=None))
