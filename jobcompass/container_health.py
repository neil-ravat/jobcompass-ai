"""Cheap liveness probes and explicit lexical/semantic readiness probes."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from urllib.request import urlopen


def check(kind):
    if kind == "worker":
        value = json.loads((Path(os.environ.get("JOBCOMPASS_DATA_DIR", "data")) / "worker-heartbeat.json").read_text())
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(value["heartbeat_at"])).total_seconds()
        os.kill(value["pid"], 0)
        return value["status"] == "running" and 0 <= age < 90
    paths = {"api": "http://127.0.0.1:8000/health", "frontend": "http://127.0.0.1:8501/_stcore/health",
             "lexical": "http://127.0.0.1:8000/ready", "semantic": "http://127.0.0.1:8000/ready?capability=semantic"}
    with urlopen(paths[kind], timeout=10) as response:
        return response.status == 200


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=["api", "frontend", "worker", "lexical", "semantic"])
    args = parser.parse_args()
    try:
        return 0 if check(args.kind) else 1
    except Exception:
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
