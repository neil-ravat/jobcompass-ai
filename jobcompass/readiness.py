"""Local capability diagnostics; never refresh sources or call an LLM."""

from collections import Counter
from datetime import datetime, timezone
import os

from .search import current_job
from .semantic import SemanticUnavailable, check_index
from .store import StoreUnavailable, read_snapshot, validate_freshness
from .freshness import freshness_counts


def readiness(required="lexical", now=None):
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must include a timezone")
    postgres = bool(os.environ.get("DATABASE_URL"))
    result = {
        "ready": False, "required_capability": required, "checked_at": now.isoformat(),
        "storage": "postgresql" if postgres else "json",
        "database": {"configured": postgres, "available": None},
        "stored_jobs": None, "currently_serveable_jobs": 0,
        "stored_status_counts": None, "last_successful_ingestion_at": None,
        "feed_fetched_at": None,
        "freshness_counts": None,
        "lexical": {"ready": False}, "semantic": {"ready": False, "available": False},
    }
    try:
        snapshot = read_snapshot()
    except StoreUnavailable as error:
        if postgres:
            # A connected but uninitialized database differs from an unavailable one.
            try:
                from .database import connect
                with connect() as conn:
                    conn.execute("SELECT 1")
                result["database"]["available"] = True
            except Exception:
                result["database"]["available"] = False
        result["lexical"]["detail"] = str(error)
        result["semantic"]["detail"] = "Job storage unavailable."
        return result
    result["database"]["available"] = True if postgres else None
    rows = snapshot["records"]
    result["freshness_counts"] = freshness_counts(rows, now)
    current = [row for row in rows if current_job(row, now)]
    result.update(stored_jobs=len(rows), stored_status_counts=dict(Counter(row.get("status", "unknown") for row in rows)),
                  last_successful_ingestion_at=snapshot.get("run_at"), feed_fetched_at=snapshot.get("feed_fetched_at"))
    try:
        validate_freshness(snapshot, now)
        result["lexical"] = {"ready": True}
        result["currently_serveable_jobs"] = len(current)
    except StoreUnavailable as error:
        result["lexical"]["detail"] = str(error)
    try:
        result["semantic"] = {**check_index(current), "ready": result["lexical"]["ready"]}
    except SemanticUnavailable as error:
        result["semantic"]["detail"] = str(error)
    result["ready"] = result[required]["ready"]
    return result
