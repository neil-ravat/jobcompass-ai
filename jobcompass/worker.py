"""Single-process refresh loop sharing the existing source and status caches."""

import argparse
import json
import os
import time
from pathlib import Path
from datetime import datetime, timezone

import requests

from .himalayas import RetryDeferred, _retry_delay, request_statistics
from .ingest import ingest, _save
from .freshness import freshness_counts
from .environment import load_environment
from .runtime import writer_lock, worker_heartbeat, WriterBusy

load_environment(profile="writer")


class RefreshFailed(RuntimeError):
    """Retain the original error for cooldown policy; expose only a safe summary."""

    def __init__(self, error, report):
        super().__init__(type(error).__name__)
        self.error, self.report = error, report


def _update_index(snapshot, data_dir, semantic):
    index_result = {"enabled": semantic}
    if semantic:
        from .semantic import MODEL, DIMENSIONS, build_index, content_hash, validate_vector
        path = Path(data_dir) / "embeddings.json"
        try:
            previous = json.loads(path.read_text())
            existing = {(row["source"], row["source_id"]): row["content_hash"] for row in previous["rows"]}
            expected = {(row["source"], row["source_id"]): content_hash(row) for row in snapshot["records"]}
            for entry in previous["rows"]:
                validate_vector(entry["vector"])
            reusable = previous["model"] == MODEL and previous["dimensions"] == DIMENSIONS and existing == expected and len(previous["rows"]) == len(expected)
        except (OSError, ValueError, TypeError, KeyError):
            reusable = False
        if reusable:
            if os.environ.get("DATABASE_URL"):
                from .database import save_vectors
                save_vectors(previous["rows"], MODEL)
            index_result = {"reused": True, "indexed": len(previous["rows"])}
        else:
            index_result = {"reused": False, **build_index(snapshot, data_dir)}
    return index_result


def refresh_once(data_dir, limit=20, max_pages=1, semantic=False):
    with writer_lock(data_dir):
        return _refresh_once(data_dir, limit, max_pages, semantic)


def _refresh_once(data_dir, limit=20, max_pages=1, semantic=False):
    report = {
        "schema_version": 1, "source": "himalayas", "started_at": datetime.now(timezone.utc).isoformat(),
        "completed_at": None, "status": "failed", "stage": "ingestion",
        "counts": None, "current_jobs": None, "stored_inactive_jobs": None,
        "records_fetched": None, "accepted_records": None, "rejected_records": None, "duplicate_records": None,
        "status_verification_failures": None, "feed_cache_used": None,
        "database": {"outcome": "not_started" if os.environ.get("DATABASE_URL") else "disabled"},
        "index": {"enabled": semantic, "outcome": "not_started" if semantic else "disabled"},
        "freshness_counts": None,
    }
    failure = None
    with request_statistics() as stats:
        try:
            snapshot = ingest(data_dir, limit=limit, max_pages=max_pages)
            report.update(counts=snapshot["counts"], feed_cache_used=snapshot["feed_cache_used"],
                          feed_fetched_at=snapshot.get("feed_fetched_at"), ingestion_at=snapshot.get("run_at"),
                          status_verification_failures=len(snapshot["status_errors"]),
                          records_fetched=0 if snapshot["feed_cache_used"] else snapshot["counts"].get("fetched"),
                          accepted_records=snapshot["counts"].get("accepted_unique"),
                          rejected_records=len(snapshot["rejected_records"]), duplicate_records=snapshot["counts"].get("duplicates"))
            now = datetime.now(timezone.utc)
            report["freshness_counts"] = freshness_counts(snapshot["records"], now)
            report["current_jobs"] = report["freshness_counts"]["current"]
            report["stored_inactive_jobs"] = sum(row.get("is_active") is False for row in snapshot["records"])
            report["stage"] = "database"
            if os.environ.get("DATABASE_URL"):
                from .database import upsert_snapshot
                report["database"] = {"outcome": "failed"}
                report["database"] = {"outcome": "updated", "stored_jobs": upsert_snapshot(snapshot)}
            report["stage"] = "embedding"
            if semantic:
                report["index"]["outcome"] = "failed"
            report["index"] = {**_update_index(snapshot, data_dir, semantic), "outcome": "updated" if semantic else "disabled"}
            report["degraded"] = bool(snapshot["status_errors"] or snapshot["rejected_records"])
            report["status"] = "degraded" if report["degraded"] else "success"
            report["stage"] = "complete"
        except Exception as error:
            failure = error
            report["error"] = type(error).__name__
        report["http"] = dict(stats)
    report["completed_at"] = datetime.now(timezone.utc).isoformat()
    try:
        _save(Path(data_dir) / "latest-ingestion-report.json", report)
    except OSError:
        report["report_persisted"] = False
    if failure is not None:
        raise RefreshFailed(failure, report) from failure
    return report


def retry_wait(error, interval):
    if isinstance(error, RetryDeferred):
        return max(interval, error.retry_after or interval)
    if isinstance(error, requests.HTTPError) and error.response is not None:
        try:
            return max(interval, _retry_delay(error.response, 0))
        except RetryDeferred as deferred:
            return max(interval, deferred.retry_after or interval)
    return interval


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path(os.environ.get("JOBCOMPASS_DATA_DIR", "data")))
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--max-pages", type=int, default=1)
    parser.add_argument("--interval", type=int, default=int(os.environ.get("JOBCOMPASS_REFRESH_INTERVAL", "300")))
    parser.add_argument("--semantic", action="store_true")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    if args.interval < 60 or not 1 <= args.limit <= 20 or args.max_pages < 1:
        parser.error("interval must be >=60, limit 1–20, max-pages >=1")
    try:
        with writer_lock(args.data_dir), worker_heartbeat(args.data_dir):
            return run_loop(args)
    except WriterBusy:
        print(json.dumps({"status": "failed", "error": "WriterBusy"}), flush=True)
        return 1


def run_loop(args):
    try:
        while True:
            delay = args.interval
            try:
                result = refresh_once(args.data_dir, args.limit, args.max_pages, args.semantic)
                print(json.dumps(result), flush=True)
                code = 2 if result["degraded"] else 0
            except RefreshFailed as error:
                delay = retry_wait(error.error, args.interval)
                print(json.dumps({**error.report, "retry_in_seconds": delay}), flush=True)
                code = 1
            if args.once:
                return code
            time.sleep(delay)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
