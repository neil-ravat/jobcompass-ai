"""Explicit administrator-only provisioning; never called by runtime services.

Run --test against the existing dedicated test database before provisioning the
application database. Reads .env.admin explicitly; never prints connection data.
"""

import argparse
import json
import os
import re
import secrets

from dotenv import dotenv_values, set_key

from .database import connect, migrate
from .environment import ENV_FILE

TABLES = ("jobs", "source_snapshots", "job_embeddings", "schema_migrations")
RUNTIME_TABLES = TABLES[:3]


def grant_runtime_access(conn, roles):
    from psycopg import sql
    for table in TABLES:
        identifier = sql.Identifier("public", table)
        conn.execute(sql.SQL("REVOKE ALL ON TABLE {} FROM PUBLIC, {}, {}").format(
            identifier, sql.Identifier(roles["reader"]), sql.Identifier(roles["writer"])))
        if table in RUNTIME_TABLES:
            conn.execute(sql.SQL("GRANT SELECT ON TABLE {} TO {}").format(identifier, sql.Identifier(roles["reader"])))
            conn.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE ON TABLE {} TO {}").format(identifier, sql.Identifier(roles["writer"])))


def configure_database(conn, roles, passwords):
    """Transactional ACL/ownership change for this dedicated application schema.

    Existing administrator and database/schema/extension ownership are preserved.
    Never rotate or modify a pre-existing role with unexpected capabilities.
    """
    from psycopg import sql
    dbname, administrator, superuser = conn.execute(
        "SELECT current_database(),current_user,(SELECT rolsuper FROM pg_roles WHERE rolname=current_user)").fetchone()
    if not superuser:
        raise ValueError("Provisioning requires the separate administrator")
    tables = conn.execute("SELECT relname,pg_get_userbyid(relowner) FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind IN ('r','p','S')").fetchall()
    if any(name not in TABLES or owner not in {administrator, roles["migrate"]} for name, owner in tables):
        raise ValueError("Unexpected schema objects or ownership; review before provisioning")
    # Verifiers are also sensitive. Prevent SQL/parameter logging in this short
    # administrator transaction; the original session settings return at commit.
    conn.execute("SET LOCAL log_statement = 'none'")
    conn.execute("SET LOCAL log_min_error_statement = 'panic'")
    conn.execute("SET LOCAL log_parameter_max_length = 0")
    conn.execute("SET LOCAL log_parameter_max_length_on_error = 0")
    for purpose, role in roles.items():
        existing = conn.execute("SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls,rolinherit,rolcanlogin FROM pg_roles WHERE rolname=%s", (role,)).fetchone()
        if existing is None:
            verifier = conn.pgconn.encrypt_password(passwords[purpose].encode(), role.encode(), b"scram-sha-256").decode()
            conn.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT PASSWORD {}").format(sql.Identifier(role), sql.Literal(verifier)))
        elif existing != (False, False, False, False, False, False, True):
            raise ValueError("Existing role has unexpected attributes; refusing to alter it")
        if conn.execute("SELECT 1 FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles WHERE rolname=%s)", (role,)).fetchone():
            raise ValueError("Unexpected role memberships; refusing to change them")
        # pg_catalog remains implicitly searched first; CREATE uses public.
        conn.execute(sql.SQL("ALTER ROLE {} SET search_path TO public").format(sql.Identifier(role)))
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(dbname)))
    conn.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
    for role in roles.values():
        conn.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM {}").format(sql.Identifier(dbname), sql.Identifier(role)))
        conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(dbname), sql.Identifier(role)))
        conn.execute(sql.SQL("REVOKE ALL ON SCHEMA public FROM {}").format(sql.Identifier(role)))
        conn.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(sql.Identifier(role)))
    owner = sql.Identifier(roles["migrate"])
    conn.execute(sql.SQL("GRANT CREATE ON SCHEMA public TO {}").format(owner))
    for table, _ in tables:
        conn.execute(sql.SQL("ALTER TABLE {} OWNER TO {}").format(sql.Identifier("public", table), owner))
    for kind in ("TABLES", "SEQUENCES", "FUNCTIONS"):
        conn.execute(sql.SQL("ALTER DEFAULT PRIVILEGES FOR ROLE {} REVOKE ALL ON {} FROM PUBLIC").format(owner, sql.SQL(kind)))
    return {"database": dbname, "administrator_preserved": administrator, "roles": roles}


def _write_private(path, values):
    # dotenv.set_key atomically replaces the file. Restrict it before and after.
    if not path.exists():
        path.touch(mode=0o600)
    os.chmod(path, 0o600)
    for key, value in values.items():
        set_key(path, key, value)
    os.chmod(path, 0o600)


def provision(test=False):
    from psycopg.conninfo import conninfo_to_dict, make_conninfo
    admin = dotenv_values(ENV_FILE.with_name(".env.admin"), interpolate=False)
    if not admin.get("DATABASE_URL") or not admin.get("PGPASSWORD"):
        raise ValueError("A private .env.admin with DATABASE_URL and PGPASSWORD is required")
    options = conninfo_to_dict(admin["DATABASE_URL"])
    dbname = options.get("dbname", "")
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", dbname) or dbname.endswith("_test"):
        raise ValueError("Use the application database in .env.admin; --test selects its existing _test database")
    dbname += "_test" if test else ""
    admin_dsn = make_conninfo(admin["DATABASE_URL"], dbname=dbname)
    roles = {purpose: f"{dbname}_{purpose}" for purpose in ("migrate", "writer", "reader")}
    test_file = ENV_FILE.with_name(".env.test")
    prior_test = dotenv_values(test_file, interpolate=False)
    passwords, urls = {}, {}
    for purpose, role in roles.items():
        path = ENV_FILE if purpose == "reader" else ENV_FILE.with_name(f".env.{purpose}")
        previous = prior_test.get(f"TEST_{purpose.upper()}_PASSWORD") if test else dotenv_values(path, interpolate=False).get("PGPASSWORD")
        with connect(admin_dsn, password=admin["PGPASSWORD"]) as conn:
            exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (role,)).fetchone()
        if exists and not previous:
            raise ValueError("Existing managed role has no private credential file; recover using administrator access")
        passwords[purpose] = previous if exists else secrets.token_urlsafe(36)
        urls[purpose] = make_conninfo(admin_dsn, user=role, password="")
        # Keep passwords exclusively in their dedicated fields, never in URLs.
        opts = conninfo_to_dict(urls[purpose]); opts.pop("password", None)
        urls[purpose] = make_conninfo(**opts)
    with connect(admin_dsn, password=admin["PGPASSWORD"]) as conn:
        result = configure_database(conn, roles, passwords)
    # Credentials are persisted before migration so a later failure is recoverable.
    if test:
        values = {"TEST_DATABASE_URL": urls["migrate"], "PGPASSWORD": passwords["migrate"]}
        for purpose in roles:
            values[f"TEST_{purpose.upper()}_URL"] = urls[purpose]
            values[f"TEST_{purpose.upper()}_PASSWORD"] = passwords[purpose]
        _write_private(test_file, values)
    else:
        for purpose in roles:
            path = ENV_FILE if purpose == "reader" else ENV_FILE.with_name(f".env.{purpose}")
            _write_private(path, {"DATABASE_URL": urls[purpose], "PGPASSWORD": passwords[purpose]})
        frontend = ENV_FILE.with_name(".env.frontend")
        if not frontend.exists():
            url = dotenv_values(ENV_FILE, interpolate=False).get("JOBCOMPASS_API_URL") or "http://127.0.0.1:8765"
            _write_private(frontend, {"JOBCOMPASS_API_URL": url})
    result["migrations_applied"] = migrate(urls["migrate"], password=passwords["migrate"])
    with connect(admin_dsn, password=admin["PGPASSWORD"]) as conn:
        grant_runtime_access(conn, roles)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true", help="Use the existing dedicated _test database and distinct test roles")
    args = parser.parse_args()
    try:
        print(json.dumps(provision(args.test)))
        return 0
    except Exception as error:
        print(json.dumps({"status": "failed", "error": type(error).__name__,
                          "detail": "Provisioning did not complete. Use the preserved administrator and private configuration to recover."}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
