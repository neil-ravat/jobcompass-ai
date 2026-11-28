"""All tests are offline; synthetic listings exist only in this directory."""

from datetime import datetime, timedelta, timezone
import os
from pathlib import Path

import pytest
import requests
from dotenv import dotenv_values

# Only the dedicated test database credentials may enter tests. Never load the
# application's database URL or provider keys into unit/AppTest execution.
test_env = Path(__file__).resolve().parent.parent / ".env.test"
for name, value in ({} if os.environ.get("JOBCOMPASS_CI") else dotenv_values(test_env, interpolate=False)).items():
    if (name.startswith("TEST_") or name == "PGPASSWORD") and value is not None:
        os.environ.setdefault(name, value)
os.environ["PYTHON_DOTENV_DISABLED"] = "1"

# The disposable container test runner gets file mounts, never password values
# in Docker environment/config output. Only dedicated test roles are accepted.
for name in ("PGPASSWORD", "TEST_MIGRATE_PASSWORD", "TEST_WRITER_PASSWORD", "TEST_READER_PASSWORD"):
    path = os.environ.pop(name + "_FILE", None)
    if path:
        os.environ[name] = Path(path).read_text().strip()

from jobcompass import himalayas


@pytest.fixture(autouse=True)
def offline(monkeypatch, tmp_path):
    monkeypatch.delattr(requests.sessions.Session, "request")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("HIMALAYAS_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY_FILE", raising=False)
    monkeypatch.delenv("HIMALAYAS_API_KEY_FILE", raising=False)
    monkeypatch.setenv("JOBCOMPASS_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("JOBCOMPASS_MODEL_CACHE", str(tmp_path / "models"))
    monkeypatch.setattr(himalayas, "_wait_for_slot", lambda: None)
    monkeypatch.setattr(himalayas.time, "sleep", lambda delay: None)


@pytest.fixture
def now():
    return datetime(2026, 11, 17, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def raw_job(now):
    return {
        "guid": "https://himalayas.app/companies/unit-test/jobs/python-test",
        "applicationLink": "https://himalayas.app/companies/unit-test/jobs/python-test?utm_source=api",
        "title": "Test-only Python developer", "companyName": "Unit test employer",
        "minSalary": None, "maxSalary": None,
        "locationRestrictions": ["India"], "timezoneRestrictions": [5.5],
        "seniority": ["Entry-level"],
        "pubDate": int(now.timestamp()),
        "expiryDate": int((now + timedelta(days=2)).timestamp()),
    }
