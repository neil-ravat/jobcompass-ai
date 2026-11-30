import os

import pytest

from jobcompass import database
from jobcompass.normalize import normalize_job
from jobcompass.semantic import MODEL, content_hash

pytestmark = pytest.mark.database


@pytest.fixture
def db():
    dsn = os.environ.get("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("TEST_DATABASE_URL not configured")
    with database.connect(dsn) as conn:
        assert conn.execute("SELECT current_database()").fetchone()[0].endswith("_test"), "Refusing non-test database"
    database.migrate(dsn)
    with database.connect(dsn) as conn:
        conn.execute("TRUNCATE job_embeddings,jobs,source_snapshots")
    yield dsn
    with database.connect(dsn) as conn:
        conn.execute("TRUNCATE job_embeddings,jobs,source_snapshots")


@pytest.fixture
def snapshot(raw_job, now):
    row = {**normalize_job(raw_job, now).to_record(), "is_active": True, "status": "open",
           "status_checked_at": now.isoformat(), "first_seen_at": now.isoformat(), "last_seen_at": now.isoformat()}
    return {"source": "himalayas", "records": [row], "feed_fetched_at": now.isoformat(),
            "attribution": {"label": "Himalayas", "url": "https://himalayas.app"}, "feed_complete": False}


def test_migrations_and_upserts_are_idempotent(db, snapshot):
    assert database.migrate(db) == []
    assert database.upsert_snapshot(snapshot, db) == 1
    assert database.upsert_snapshot(snapshot, db) == 1
    result = database.read_snapshot(db)
    row = result["records"][0]
    assert row["source_id"] == snapshot["records"][0]["source_id"]
    assert row["application_url"] == snapshot["records"][0]["application_url"]
    assert row["first_seen_at"] == snapshot["records"][0]["first_seen_at"]


def test_sql_vector_search_and_content_invalidation(db, snapshot):
    database.upsert_snapshot(snapshot, db)
    row = snapshot["records"][0]
    vector = [1.0] + [0.0]*383
    database.save_vectors([{**row, "vector": vector, "content_hash": content_hash(row)}], MODEL, db)
    assert database.vector_scores([row], vector, MODEL, db)[(row["source"], row["source_id"])] == pytest.approx(1)
    assert database.vector_scores([{**row, "title": "changed"}], vector, MODEL, db) == {}


def test_invalid_provenance_does_not_write(db, snapshot):
    snapshot["records"][0]["application_url"] = "https://example.invalid/invented"
    with pytest.raises(ValueError, match="provenance"):
        database.upsert_snapshot(snapshot, db)
    with database.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM jobs").fetchone()[0] == 0


def test_closed_status_and_expiry_are_preserved(db, snapshot):
    database.upsert_snapshot(snapshot, db)
    snapshot["records"][0].update(status="closed", is_active=False)
    database.upsert_snapshot(snapshot, db)
    row = database.read_snapshot(db)["records"][0]
    assert row["status"] == "closed" and not row["is_active"]
    assert row["expires_at"] == snapshot["records"][0]["expires_at"]


@pytest.mark.parametrize("legacy", [False, True])
def test_invalid_expiry_survives_sql_round_trip_and_is_withheld(db, snapshot, raw_job, now, legacy):
    from jobcompass.freshness import classify_job_freshness
    from jobcompass.search import SearchParams, filter_jobs
    raw_job["expiryDate"] = "tomorrow"
    snapshot["records"][0].update(normalize_job(raw_job, now).to_record())
    if legacy:
        snapshot["records"][0].pop("expiry_state")
    database.upsert_snapshot(snapshot, db)
    records = database.read_snapshot(db)["records"]
    assert records[0]["raw_payload"]["expiryDate"] == "tomorrow"
    assert records[0]["expiry_state"] == "invalid"
    assert classify_job_freshness(records[0], now) == "invalid_timestamp"
    assert filter_jobs(records, SearchParams(), now) == []


def test_legacy_valid_snapshot_import_preserves_embedding_and_provenance(db, snapshot):
    row = snapshot["records"][0]
    row.pop("expiry_state")
    original_hash = content_hash(row)
    database.upsert_snapshot(snapshot, db)
    stored = database.read_snapshot(db)["records"][0]
    assert stored["expiry_state"] == "valid" and "expiry_state" not in row
    assert content_hash(stored) == original_hash
    row["expiry_state"] = "missing"  # A supplied contradictory marker is not trusted.
    with pytest.raises(ValueError, match="provenance"):
        database.upsert_snapshot(snapshot, db)


def test_readiness_uses_postgres_and_matching_vectors(db, snapshot, monkeypatch, now):
    from jobcompass import readiness, semantic
    monkeypatch.setenv("DATABASE_URL", db)
    # Model I/O is isolated here; SQL storage and vector queries are real.
    monkeypatch.setattr(semantic, "embedding_model", lambda **kwargs: object())
    database.upsert_snapshot(snapshot, db)
    result = readiness.readiness(now=now)
    assert result["database"]["available"] and result["ready"]
    assert not result["semantic"]["ready"]
    row = snapshot["records"][0]
    database.save_vectors([{**row, "vector": [1.0]+[0.0]*383, "content_hash": content_hash(row)}], MODEL, db)
    result = readiness.readiness(required="semantic", now=now)
    assert result["ready"] and result["currently_serveable_jobs"] == 1
    assert result["semantic"]["checked_jobs"] == 1
