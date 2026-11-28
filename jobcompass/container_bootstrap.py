"""One-off container bootstrap reusing the audited role and migration modules."""

import json
import os
from pathlib import Path
import shutil
import tempfile

from . import database
from .db_security import configure_database, grant_runtime_access
from .ingest import _save
from .runtime import writer_lock, WriterBusy


def bootstrap():
    from psycopg.conninfo import conninfo_to_dict, make_conninfo
    dsn = os.environ["DATABASE_URL"]
    name = conninfo_to_dict(dsn)["dbname"]
    passwords = {purpose: Path(f"/run/secrets/db_{purpose}").read_text().strip()
                 for purpose in ("admin", "migrate", "writer", "reader")}
    if not all(passwords.values()):
        raise ValueError("Empty database secret")
    roles = {purpose: f"{name}_{purpose}" for purpose in ("migrate", "writer", "reader")}
    with database.connect(dsn, password=passwords["admin"]) as conn:
        result = configure_database(conn, roles, passwords)
    result["migrations_applied"] = database.migrate(make_conninfo(dsn, user=roles["migrate"]), password=passwords["migrate"])
    with database.connect(dsn, password=passwords["admin"]) as conn:
        grant_runtime_access(conn, roles)
    data = Path(os.environ.get("JOBCOMPASS_DATA_DIR", "/data"))
    seed = Path(os.environ.get("JOBCOMPASS_SEED_DIR", "/seed"))
    try:
        with writer_lock(data):
            for filename in ("jobs.json", "himalayas-feed.json", "embeddings.json"):
                if not (data / filename).exists() and (seed / filename).is_file():
                    _save(data / filename, json.loads((seed / filename).read_text()))
            cache = Path(os.environ.get("JOBCOMPASS_MODEL_CACHE", "/models"))
            cache.mkdir(parents=True, exist_ok=True)
            for model in (seed / "models").glob("models--Qdrant--all-MiniLM-L6-v2-onnx"):
                if not (cache / model.name).exists():
                    with tempfile.TemporaryDirectory(dir=cache) as temporary:
                        copied = Path(temporary) / model.name
                        shutil.copytree(model, copied)
                        copied.rename(cache / model.name)
            if (data / "jobs.json").exists():
                # Only the writer identity persists genuine cached records/vectors.
                os.environ["DATABASE_URL"] = make_conninfo(dsn, user=roles["writer"])
                os.environ["PGPASSWORD_FILE"] = "/run/secrets/db_writer"
                snapshot = json.loads((data / "jobs.json").read_text())
                result["stored_jobs"] = database.upsert_snapshot(snapshot)
                from .semantic import MODEL, DIMENSIONS, content_hash
                if (data / "embeddings.json").exists():
                    index = json.loads((data / "embeddings.json").read_text())
                    expected = {(row["source"], row["source_id"]): content_hash(row) for row in snapshot["records"]}
                    actual = {(row["source"], row["source_id"]): row["content_hash"] for row in index["rows"]}
                    if index["model"] == MODEL and index["dimensions"] == DIMENSIONS and actual == expected:
                        database.save_vectors(index["rows"], MODEL)
                        result["cached_vectors_imported"] = len(index["rows"])
    except WriterBusy:
        # An already-running worker owns persistence. Repeated Compose startup
        # may recheck schema/roles but must not import over that worker.
        result["seed_import"] = "skipped_active_writer"
    return result


def main():
    try:
        print(json.dumps({"status": "success", **bootstrap()}), flush=True)
        return 0
    except Exception as error:
        print(json.dumps({"status": "failed", "error": type(error).__name__}), flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
