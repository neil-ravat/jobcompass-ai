"""Local shared-volume writer exclusion and process heartbeat; no source calls."""

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
import fcntl
import os
from pathlib import Path
import threading

_held = ContextVar("writer_locks", default=frozenset())


class WriterBusy(RuntimeError):
    pass


@contextmanager
def writer_lock(data_dir):
    path = Path(data_dir).resolve()
    if path in _held.get():
        yield
        return
    path.mkdir(parents=True, exist_ok=True)
    with (path / ".ingestion.lock").open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise WriterBusy("Another ingestion writer owns this data directory") from None
        token = _held.set(_held.get() | {path})
        try:
            yield
        finally:
            _held.reset(token)
            fcntl.flock(handle, fcntl.LOCK_UN)


@contextmanager
def worker_heartbeat(data_dir):
    from .ingest import _save
    stop = threading.Event()
    started = datetime.now(timezone.utc).isoformat()
    def publish():
        _save(Path(data_dir) / "worker-heartbeat.json", {
            "pid": os.getpid(), "started_at": started,
            "heartbeat_at": datetime.now(timezone.utc).isoformat(), "status": "running",
        })
    def tick():
        while not stop.wait(20):
            publish()
    publish()
    thread = threading.Thread(target=tick, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join()
        _save(Path(data_dir) / "worker-heartbeat.json", {
            "pid": os.getpid(), "started_at": started,
            "heartbeat_at": datetime.now(timezone.utc).isoformat(), "status": "stopped",
        })
