"""Load only this repository's local configuration, never shell code."""

import os
from pathlib import Path

from dotenv import dotenv_values

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def secret_value(name):
    """Read a per-service mounted secret without exporting it or logging values."""
    path = os.environ.get(name + "_FILE")
    return Path(path).read_text().strip() if path else os.environ.get(name)


def load_environment(names=None, *, profile="reader"):
    """Export missing values; existing process settings win, including blanks.

    No parent-directory search, shell execution or variable interpolation. The
    frontend can select its HTTP setting without importing backend credentials.
    """
    if os.environ.get("PYTHON_DOTENV_DISABLED", "").lower() in {"1", "true", "yes"}:
        return
    if profile not in {"reader", "writer", "migrate", "frontend"}:
        raise ValueError("Unknown environment profile")
    if profile == "frontend":
        # The frontend must not even parse the backend credential file.
        values = dotenv_values(ENV_FILE.with_name(".env.frontend"), interpolate=False)
        names = {"JOBCOMPASS_API_URL"}
    else:
        values = dotenv_values(ENV_FILE, interpolate=False)
    if profile in {"writer", "migrate"}:
        # Runtime processes never load .env.admin. Writers/migrations also do not
        # inherit the reader's password from the shared root file.
        database_enabled = bool(values.get("DATABASE_URL"))
        for key in ("DATABASE_URL", "PGPASSWORD"):
            values.pop(key, None)
        private = dotenv_values(ENV_FILE.with_name(f".env.{profile}"), interpolate=False)
        values.update({key: value for key, value in private.items() if key in {"DATABASE_URL", "PGPASSWORD"}})
        if database_enabled and "DATABASE_URL" not in os.environ and not values.get("DATABASE_URL"):
            raise RuntimeError(f"Missing {profile} database configuration; refusing a reader or JSON fallback")
    for name, value in values.items():
        if value is not None and (names is None or name in names):
            os.environ.setdefault(name, value)
