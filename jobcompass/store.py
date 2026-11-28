"""Read the real ingestion snapshot; no network or fabricated fallback on reads."""

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .freshness import freshness_counts


class StoreUnavailable(RuntimeError):
    pass


def read_snapshot():
    """Read validated structure even when stale, for operational diagnostics."""
    path = Path(os.environ.get("JOBCOMPASS_DATA_DIR", "data")) / "jobs.json"
    try:
        if os.environ.get("DATABASE_URL"):
            try:
                from .database import read_snapshot as database_snapshot
                snapshot = database_snapshot()
            except Exception as error:
                raise StoreUnavailable("PostgreSQL unavailable or not initialized. Check database configuration and migrations.") from error
        else:
            snapshot = json.loads(path.read_text())
        if not isinstance(snapshot["records"], list):
            raise ValueError("records must be a list")
        for row in snapshot["records"]:
            if not isinstance(row, dict) or not all(isinstance(row.get(key), str) and row[key]
                    for key in ("source", "source_id", "title", "company", "application_url")):
                raise ValueError("Invalid normalized job")
        return snapshot
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise StoreUnavailable("Job snapshot is missing or invalid. Run python -m jobcompass.") from error


def validate_freshness(snapshot, now):
    """Preserve serving policy; diagnostics can inspect a stale snapshot separately."""
    try:
        fetched = datetime.fromisoformat(snapshot["feed_fetched_at"])
        if fetched.tzinfo is None or not timedelta(0) <= now - fetched < timedelta(hours=24):
            raise StoreUnavailable("Feed is stale. Run python -m jobcompass to refresh it.")
    except (KeyError, ValueError, TypeError) as error:
        raise StoreUnavailable("Job snapshot has an invalid feed timestamp.") from error
    counts = freshness_counts(snapshot["records"], now)
    if snapshot.get("status_errors") and not counts["current"]:
        raise StoreUnavailable("Job status verification failed. Run python -m jobcompass to retry.")
    if (counts["unverified"] or counts["invalid_timestamp"]) and not counts["current"]:
        raise StoreUnavailable("Job status needs refreshing. Run python -m jobcompass.")


def load_snapshot():
    snapshot = read_snapshot()
    validate_freshness(snapshot, datetime.now(timezone.utc))
    return snapshot
