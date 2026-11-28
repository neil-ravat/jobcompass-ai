import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from jobcompass import readiness as diagnostic
from jobcompass.api import app
from jobcompass.normalize import normalize_job
from jobcompass.semantic import SemanticUnavailable
from jobcompass.store import StoreUnavailable


@pytest.fixture
def snapshot(raw_job, monkeypatch, tmp_path):
    now = datetime.now(timezone.utc)
    raw_job["expiryDate"] = int((now + timedelta(days=2)).timestamp())
    row = {**normalize_job(raw_job, now).to_record(), "status": "open", "is_active": True,
           "status_checked_at": now.isoformat()}
    data = {"records": [row], "feed_fetched_at": now.isoformat(), "run_at": now.isoformat()}
    monkeypatch.setenv("JOBCOMPASS_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(diagnostic, "check_index", lambda rows: {"available": True, "checked_jobs": len(rows)})
    def save():
        (tmp_path / "jobs.json").write_text(json.dumps(data))
    save()
    return data, save, now


def test_ready_reports_real_counts_and_optional_key_is_not_required(snapshot):
    with TestClient(app) as client:
        for path in ("/ready", "/ready?capability=semantic"):
            response = client.get(path)
            assert response.status_code == 200
            result = response.json()
            assert result["stored_jobs"] == result["currently_serveable_jobs"] == 1
            assert result["stored_status_counts"] == {"open": 1}
            assert result["last_successful_ingestion_at"] == snapshot[0]["run_at"]
            assert result["database"] == {"configured": False, "available": None}
            assert result["freshness_counts"] == {"current": 1, "expired": 0, "inactive": 0,
                                                  "unverified": 0, "invalid_timestamp": 0}
        assert client.get("/ready?capability=unknown").status_code == 422


@pytest.mark.parametrize("field,age", [("feed_fetched_at", timedelta(hours=24)), ("status_checked_at", timedelta(minutes=10))])
def test_readiness_exact_boundaries_and_stored_open_is_not_current(snapshot, field, age):
    data, save, now = snapshot
    target = data if field == "feed_fetched_at" else data["records"][0]
    target[field] = (now - age).isoformat()
    save()
    result = diagnostic.readiness(now=now)
    assert not result["ready"]
    assert result["stored_jobs"] == 1 and result["currently_serveable_jobs"] == 0
    assert result["stored_status_counts"] == {"open": 1}
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 503


def test_missing_index_does_not_block_lexical(snapshot, monkeypatch):
    def unavailable(rows):
        raise SemanticUnavailable("Index missing")
    monkeypatch.setattr(diagnostic, "check_index", unavailable)
    with TestClient(app) as client:
        assert client.get("/ready").status_code == 200
        response = client.get("/ready?capability=semantic")
        assert response.status_code == 503
        assert response.json()["lexical"]["ready"]


def test_missing_snapshot_has_no_claimed_counts(monkeypatch, tmp_path):
    monkeypatch.setenv("JOBCOMPASS_DATA_DIR", str(tmp_path))
    with TestClient(app) as client:
        response = client.get("/ready")
        assert response.status_code == 503
        assert response.json()["stored_jobs"] is None


def test_database_failure_is_redacted(monkeypatch):
    from jobcompass import database
    monkeypatch.setenv("DATABASE_URL", "postgresql://unavailable.invalid/test")
    def fail(*args):
        raise RuntimeError("private configuration must not escape")
    monkeypatch.setattr(database, "connect", fail)
    with TestClient(app) as client:
        response = client.get("/ready")
        assert response.status_code == 503
        assert not response.json()["database"]["available"]
        assert "private configuration" not in response.text


def test_connected_uninitialized_database_is_distinct(monkeypatch):
    from unittest.mock import MagicMock
    from jobcompass import database
    monkeypatch.setenv("DATABASE_URL", "postgresql://test-only/test")
    monkeypatch.setattr(database, "connect", MagicMock())
    def fail():
        raise StoreUnavailable("No snapshot")
    monkeypatch.setattr(diagnostic, "read_snapshot", fail)
    result = diagnostic.readiness()
    assert not result["ready"] and result["database"]["available"]


@pytest.mark.parametrize("value", [None, "bad", "2026-11-28T12:00:00"])
def test_invalid_feed_timestamp_fails_closed(snapshot, value):
    data, save, _ = snapshot
    data["feed_fetched_at"] = value
    save()
    assert not diagnostic.readiness()["ready"]


@pytest.mark.parametrize("changes,category,ready", [
    ({"status": "unverified", "is_active": False}, "unverified", False),
    ({"status_checked_at": "bad"}, "invalid_timestamp", False),
    ({"status": "closed", "is_active": False}, "inactive", True),
])
def test_unverified_and_closed_corpora_have_different_readiness(snapshot, changes, category, ready):
    data, save, now = snapshot
    data["records"][0].update(changes)
    save()
    result = diagnostic.readiness(now=now)
    assert result["ready"] is ready
    assert result["freshness_counts"][category] == 1
    assert result["currently_serveable_jobs"] == 0
