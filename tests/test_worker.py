import json

import pytest
import requests

from jobcompass import semantic, worker
from jobcompass.himalayas import RetryDeferred
from jobcompass.normalize import normalize_job


def test_refresh_reuses_unchanged_embeddings(monkeypatch, tmp_path, raw_job, now):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    row = normalize_job(raw_job, now).to_record()
    snapshot = {"records": [row], "counts": {"stored": 1}, "feed_cache_used": True, "status_errors": [], "rejected_records": []}
    monkeypatch.setattr(worker, "ingest", lambda *args, **kwargs: snapshot)
    index = {"model": semantic.MODEL, "dimensions": 384, "rows": [{"source": row["source"], "source_id": row["source_id"],
        "content_hash": semantic.content_hash(row), "vector": [1.0]+[0.0]*383}]}
    (tmp_path / "embeddings.json").write_text(json.dumps(index))
    # Eligibility changes must not waste an unchanged embedding or drop its vector.
    row.update(salary_min="50000", currency="INR", salary_period="annual",
               location_restrictions=[], status="closed", is_active=False)
    monkeypatch.setattr(semantic, "build_index", lambda *args: pytest.fail("Unchanged index should not regenerate"))
    result = worker.refresh_once(tmp_path, semantic=True)
    assert result["index"]["reused"] and result["feed_cache_used"]


def test_worker_honors_long_provider_cooldown():
    assert worker.retry_wait(RetryDeferred("wait", retry_after=3600), 300) == 3600
    response = requests.Response()
    response.status_code = 429
    response.headers["Retry-After"] = "7200"
    assert worker.retry_wait(requests.HTTPError(response=response), 300) == 7200


def test_structured_success_report_has_counts_times_and_no_payload(monkeypatch, tmp_path, raw_job):
    from datetime import datetime, timedelta, timezone
    from jobcompass import himalayas
    now = datetime.now(timezone.utc)
    raw_job["expiryDate"] = int((now + timedelta(days=1)).timestamp())
    monkeypatch.setattr(himalayas, "fetch_page", lambda **kwargs: {"jobs": [raw_job, raw_job, None]})
    monkeypatch.setattr(himalayas, "fetch_job", lambda guid: raw_job)
    result = worker.refresh_once(tmp_path)
    assert result["status"] == "degraded"
    assert result["counts"]["fetched"] == 3
    assert result["counts"]["accepted_unique"] == 1
    assert result["counts"]["rejected"] == result["counts"]["duplicates"] == 1
    assert result["current_jobs"] == 1 and result["status_verification_failures"] == 0
    assert datetime.fromisoformat(result["completed_at"]) >= datetime.fromisoformat(result["started_at"])
    assert result["database"]["outcome"] == result["index"]["outcome"] == "disabled"
    assert raw_job["title"] not in json.dumps(result)
    assert json.loads((tmp_path / "latest-ingestion-report.json").read_text()) == result


def test_failed_refresh_report_preserves_previous_data_and_redacts_error(monkeypatch, tmp_path):
    path = tmp_path / "jobs.json"
    path.write_text('{"records": []}')
    original = path.read_bytes()
    def fail(*args, **kwargs):
        raise requests.Timeout("private configuration")
    monkeypatch.setattr(worker, "ingest", fail)
    with pytest.raises(worker.RefreshFailed) as caught:
        worker.refresh_once(tmp_path, semantic=True)
    report = caught.value.report
    assert report["status"] == "failed" and report["stage"] == "ingestion"
    assert report["counts"] is None
    assert report["database"]["outcome"] == "disabled"
    assert report["index"]["outcome"] == "not_started"
    assert report["error"] == "Timeout" and "private configuration" not in json.dumps(report)
    assert path.read_bytes() == original


@pytest.mark.parametrize("stage", ["database", "embedding"])
def test_partial_persistence_failure_reports_the_failed_stage(monkeypatch, tmp_path, stage):
    from jobcompass import database
    snapshot = {"records": [], "counts": {"stored": 0}, "feed_cache_used": True,
                "status_errors": [], "rejected_records": []}
    monkeypatch.setattr(worker, "ingest", lambda *a, **kw: snapshot)
    monkeypatch.setenv("DATABASE_URL", "postgresql://unit-test/test")
    def fail(*args):
        raise RuntimeError("private details")
    monkeypatch.setattr(database, "upsert_snapshot", fail if stage == "database" else lambda s: 0)
    monkeypatch.setattr(worker, "_update_index", fail)
    with pytest.raises(worker.RefreshFailed) as caught:
        worker.refresh_once(tmp_path, semantic=True)
    report = caught.value.report
    assert report["stage"] == stage and report["status"] == "failed"
    assert report["database"]["outcome"] == ("failed" if stage == "database" else "updated")
    assert report["index"]["outcome"] == ("not_started" if stage == "database" else "failed")


def test_once_failure_outputs_summary_and_respects_cooldown(monkeypatch, tmp_path, capsys):
    import sys
    monkeypatch.setattr(sys, "argv", ["worker", "--once", "--data-dir", str(tmp_path)])
    def fail(*args, **kwargs):
        raise RetryDeferred("do not print secret-like messages", retry_after=3600)
    monkeypatch.setattr(worker, "ingest", fail)
    assert worker.main() == 1
    report = json.loads(capsys.readouterr().out)
    assert report["retry_in_seconds"] == 3600 and report["status"] == "failed"
    assert "secret-like" not in json.dumps(report)
