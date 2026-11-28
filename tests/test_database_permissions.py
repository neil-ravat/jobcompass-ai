"""Real isolated PostgreSQL permission checks; synthetic jobs stay in _test."""

import os
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from jobcompass import database, semantic
from jobcompass.normalize import normalize_job

pytestmark = pytest.mark.database


def connection(role):
    return database.connect(os.environ[f"TEST_{role.upper()}_URL"],
                            password=os.environ[f"TEST_{role.upper()}_PASSWORD"])


def use_role(monkeypatch, role):
    monkeypatch.setenv("DATABASE_URL", os.environ[f"TEST_{role.upper()}_URL"])
    monkeypatch.setenv("PGPASSWORD", os.environ[f"TEST_{role.upper()}_PASSWORD"])


@pytest.fixture
def secured_db(monkeypatch, raw_job):
    required = [f"TEST_{role}_{field}" for role in ("READER", "WRITER", "MIGRATE") for field in ("URL", "PASSWORD")]
    if not all(os.environ.get(key) for key in required):
        pytest.skip("Run isolated database-security provisioning with --test first")
    names = []
    for role in ("reader", "writer", "migrate"):
        with connection(role) as conn:
            name = conn.execute("SELECT current_database()").fetchone()[0]
            assert name.endswith("_test"), "Refusing non-test database"
            names.append(name)
    assert len(set(names)) == 1, "All permission tests must use the same isolated database"
    with connection("migrate") as conn:
        conn.execute("TRUNCATE job_embeddings,jobs,source_snapshots")
    now = datetime.now(timezone.utc)
    raw_job["expiryDate"] = int((now + timedelta(days=1)).timestamp())
    row = {**normalize_job(raw_job, now).to_record(), "is_active": True, "status": "open",
           "status_checked_at": now.isoformat(), "first_seen_at": now.isoformat(), "last_seen_at": now.isoformat()}
    snapshot = {"source": "himalayas", "records": [row], "feed_fetched_at": now.isoformat(), "run_at": now.isoformat(),
                "attribution": {"label": "Himalayas", "url": "https://himalayas.app"}, "feed_complete": False}
    use_role(monkeypatch, "writer")
    database.upsert_snapshot(snapshot)
    vector = [1.0] + [0.0]*383
    database.save_vectors([{**row, "vector": vector, "content_hash": semantic.content_hash(row)}], semantic.MODEL)
    yield snapshot
    with connection("migrate") as conn:
        conn.execute("TRUNCATE job_embeddings,jobs,source_snapshots")


@pytest.mark.parametrize("role", ["reader", "writer", "migrate"])
def test_role_has_no_elevated_attributes_or_memberships(secured_db, role):
    with connection(role) as conn:
        attributes = conn.execute("SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls,rolinherit FROM pg_roles WHERE rolname=current_user").fetchone()
        assert attributes == (False,)*6
        assert conn.execute("SELECT count(*) FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles WHERE rolname=current_user)").fetchone()[0] == 0


@pytest.mark.parametrize("role", ["reader", "writer"])
@pytest.mark.parametrize("statement", [
    "DELETE FROM jobs WHERE false",
    "TRUNCATE jobs CASCADE",
    "ALTER TABLE jobs ADD COLUMN forbidden_test_column integer",
    "CREATE TABLE public.forbidden_test_table(id integer)",
    "CREATE TEMP TABLE forbidden_test_temp(id integer)",
    "CREATE SCHEMA forbidden_test_schema",
    "CREATE ROLE forbidden_test_role",
    "ALTER SYSTEM SET work_mem='8MB'",
    "SELECT rolpassword FROM pg_authid",
    "SELECT * FROM schema_migrations",
])
def test_runtime_roles_cannot_use_unnecessary_privileges(secured_db, role, statement):
    import psycopg
    conn = connection(role)
    try:
        if statement.startswith("ALTER SYSTEM"):
            conn.autocommit = True
            assert not conn.execute("SELECT has_parameter_privilege('work_mem','ALTER SYSTEM')").fetchone()[0]
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute(statement)
    finally:
        conn.rollback()
        conn.close()


@pytest.mark.parametrize("table", ["jobs", "source_snapshots", "job_embeddings"])
@pytest.mark.parametrize("operation", ["INSERT INTO {table} SELECT * FROM {table} WHERE false", "UPDATE {table} SET source=source WHERE false"])
def test_reader_cannot_insert_or_update(secured_db, table, operation):
    import psycopg
    conn = connection("reader")
    try:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute(operation.format(table=table))  # Fixed test identifiers only.
    finally:
        conn.rollback()
        conn.close()


def test_writer_upserts_embeddings_and_reader_queries(secured_db, monkeypatch):
    assert database.upsert_snapshot(secured_db) == 1
    row = secured_db["records"][0]
    vector = [0.0, 1.0]+[0.0]*382
    database.save_vectors([{**row, "vector": vector, "content_hash": semantic.content_hash(row)}], semantic.MODEL)
    use_role(monkeypatch, "reader")
    assert database.read_snapshot()["records"] == secured_db["records"]
    assert database.vector_scores([row], vector, semantic.MODEL)[(row["source"],row["source_id"])] == pytest.approx(1)


def test_reader_api_search_readiness_and_stale_failure(secured_db, monkeypatch):
    from jobcompass.api import app
    use_role(monkeypatch, "reader")
    monkeypatch.setattr(semantic, "embedding_model", lambda **kwargs: object())
    monkeypatch.setattr(semantic, "embed_texts", lambda texts: [[1.0]+[0.0]*383 for _ in texts])
    with TestClient(app) as client:
        for path in ("/jobs", "/recommendations?q=python", "/search?q=python", "/ready", "/ready?capability=semantic"):
            response = client.get(path)
            assert response.status_code == 200
        assert client.get("/search?q=python").json()["total"] == 1
        use_role(monkeypatch, "writer")
        secured_db["records"][0]["status_checked_at"] = (datetime.now(timezone.utc)-timedelta(minutes=11)).isoformat()
        database.upsert_snapshot(secured_db)
        use_role(monkeypatch, "reader")
        assert client.get("/ready").status_code == 503
        assert client.get("/jobs").status_code == 503


def test_migration_role_can_create_alter_and_migrate_without_public_grants(secured_db, monkeypatch):
    from psycopg.conninfo import conninfo_to_dict
    use_role(monkeypatch, "migrate")
    assert database.migrate() == []
    conn = connection("migrate")
    try:
        conn.execute("CREATE TABLE public.permission_migration_probe(id integer)")
        conn.execute("ALTER TABLE public.permission_migration_probe ADD COLUMN value text")
        assert not conn.execute("SELECT has_table_privilege(%s, 'public.permission_migration_probe', 'SELECT')", (conninfo_to_dict(os.environ['TEST_READER_URL'])['user'],)).fetchone()[0]
        conn.execute("CREATE FUNCTION public.permission_probe() RETURNS integer LANGUAGE sql AS 'SELECT 1'")
        assert conn.execute("SELECT count(*) FROM pg_proc p, LATERAL aclexplode(p.proacl) a WHERE p.proname='permission_probe' AND a.grantee=0").fetchone()[0] == 0
    finally:
        conn.rollback()
        conn.close()


def test_public_database_and_schema_privileges_are_removed(secured_db):
    with connection("reader") as conn:
        assert conn.execute("SELECT count(*) FROM pg_database d, LATERAL aclexplode(d.datacl) a WHERE d.datname=current_database() AND a.grantee=0").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM pg_namespace n, LATERAL aclexplode(n.nspacl) a WHERE n.nspname='public' AND a.grantee=0").fetchone()[0] == 0


@pytest.mark.parametrize("role", ["reader", "writer"])
def test_exact_effective_table_grants_and_no_owner_membership(secured_db, role):
    with connection(role) as conn:
        for table in ("jobs", "source_snapshots", "job_embeddings", "schema_migrations"):
            permissions = [conn.execute("SELECT has_table_privilege(current_user,%s,%s)", (table, privilege)).fetchone()[0]
                           for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER")]
            expected = [False]*7 if table == "schema_migrations" else [True,role=="writer",role=="writer",False,False,False,False]
            assert permissions == expected
        assert not conn.execute("SELECT has_database_privilege(current_database(),'CREATE') OR has_database_privilege(current_database(),'TEMP')").fetchone()[0]


@pytest.mark.parametrize("role", ["reader", "writer"])
def test_runtime_cannot_assume_migration_role(secured_db, role):
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import conninfo_to_dict
    conn = connection(role)
    try:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute(sql.SQL("SET ROLE {}").format(sql.Identifier(conninfo_to_dict(os.environ['TEST_MIGRATE_URL'])['user'])))
    finally:
        conn.rollback()
        conn.close()


def test_migration_ddl_from_empty_tables_is_transactionally_reversible(secured_db):
    from pathlib import Path
    conn = connection("migrate")
    try:
        conn.execute("DROP TABLE job_embeddings,jobs,source_snapshots,schema_migrations")
        conn.execute("CREATE TABLE schema_migrations(version text PRIMARY KEY, checksum text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())")
        conn.execute((Path(__file__).resolve().parent.parent / 'migrations/001_jobs_and_vectors.sql').read_text())
        assert conn.execute("SELECT count(*) FROM jobs").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind='r' AND pg_get_userbyid(relowner)=current_user").fetchone()[0] == 4
    finally:
        conn.rollback()
        conn.close()
    with connection("reader") as verify:
        assert verify.execute("SELECT count(*) FROM jobs").fetchone()[0] == 1
