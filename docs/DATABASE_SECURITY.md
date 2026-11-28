# Database roles, configuration and recovery

JTP-JC-4A keeps the existing PostgreSQL database, SQL schema and pgvector retrieval.
No normal application service requires the cluster administrator login.

## Audited SQL and permission matrix

| Actor | Actual operations | Granted authority |
| --- | --- | --- |
| Administrator `jobcompass` | Install pgvector, create managed logins, assign ownership/ACLs, backup/recovery | Existing superuser retained; database owner and extension owner unchanged |
| Migrator `jobcompass_migrate` | Advisory migration lock; create/read/insert migration ledger; execute trusted migration DDL | CONNECT; public schema USAGE/CREATE; ownership of the four application tables |
| Writer `jobcompass_writer` | Jobs and source metadata upserts; embedding upserts; conflict expressions/counts | CONNECT, schema USAGE; SELECT/INSERT/UPDATE on jobs, source_snapshots, job_embeddings |
| Reader `jobcompass_reader` | Read job records/source metadata; exact vector query; SELECT 1 readiness probe | CONNECT, schema USAGE; SELECT on those three data tables |
| Test roles | The same operations against the existing `_test` database | Distinct `_test_migrate`, `_test_writer`, `_test_reader` roles; no application DB grants |

All managed logins are NOSUPERUSER, NOCREATEDB, NOCREATEROLE, NOREPLICATION,
NOBYPASSRLS and NOINHERIT, with no role memberships. Runtime roles do not own tables
and cannot DELETE, TRUNCATE, ALTER, create schemas/tables/temp tables, create roles,
assume the migrator role, change server settings or read password verifiers.
They have no access to schema_migrations. Writer SELECT is needed by upsert conflict
expressions and counts; no DELETE grant is needed because ingestion retains history.

The original administrator retains full access. Database ownership stays with it;
public schema ownership stays with pg_database_owner. Only application-table
ownership moves to the migrator. PUBLIC database CONNECT/TEMP and schema USAGE/CREATE
are removed in these dedicated application/test databases. Runtime grants name only
three tables. Future migration-created tables/sequences/functions receive no PUBLIC
grants, and new tables require explicit reviewed runtime grants. Existing pgvector
functions retain ordinary EXECUTE defaults; schema access is restricted and the
public schema contained no SECURITY DEFINER functions during the audit.

Object ownership permits DDL beyond ordinary grants; removing only INSERT would
not constrain a table owner. See [PostgreSQL privileges](https://www.postgresql.org/docs/16/ddl-priv.html)
and [default privileges](https://www.postgresql.org/docs/16/sql-alterdefaultprivileges.html).

## Private credential profiles

| File | Contents and consumer |
| --- | --- |
| `.env` | Reader DATABASE_URL/PGPASSWORD, shared backend settings and optional provider settings; API/evaluation |
| `.env.writer` | Writer DATABASE_URL/PGPASSWORD only; ingestion, refresh, manage sync/embed |
| `.env.migrate` | Migrator DATABASE_URL/PGPASSWORD only; manage migrate |
| `.env.admin` | Existing administrator DATABASE_URL/PGPASSWORD; native explicit provisioning only |
| `.env.test` | TEST_DATABASE_URL/PGPASSWORD for test migration/cleanup, plus TEST_MIGRATE_URL/PASSWORD, TEST_WRITER_URL/PASSWORD, TEST_READER_URL/PASSWORD |
| `.env.frontend` | JOBCOMPASS_API_URL only; Streamlit never parses the backend credential file |

All these files are ignored and mode 0600. Secrets are never part of URL fields,
Git, Docker build contexts or image layers. Exported process variables win, including
an explicitly blank DATABASE_URL for JSON mode; do not accidentally export an admin
connection into a runtime process. The writer/migrator loader refuses missing
profile credentials instead of falling back to the reader or silently skipping DB
persistence. It never reads .env.admin. Profile separation prevents accidental
credential loading; files still share the local user's OS permissions. It is not
an OS-level sandbox against arbitrary code running as that same user.

Do not source environment files, print resolved Compose configuration, use shell
tracing, or paste passwords into chat. The frontend file contains no database or
provider credentials. An exported JOBCOMPASS_API_URL can override its HTTP URL.

## Provision or reproduce safely

The database and dedicated `_test` database must already exist. This command does
not create another database or reset a cluster. PostgreSQL must have pgvector
installed on disk. In a private `.env.admin`, enter the existing administrator's
password locally, with a password-free DATABASE_URL for the application database.
The safe `.env.example` describes every profile without genuine credential values.

First run in the isolated database and verify permissions:

```sh
.venv/bin/python -m jobcompass.db_security --test
uv run --locked --all-extras --offline python -m pytest tests/test_database_permissions.py tests/test_environment.py -q
```

Back up the application database/configuration before applying the same design:

```sh
.venv/bin/python -m jobcompass.db_security
.venv/bin/python -m jobcompass.manage migrate
.venv/bin/python -m jobcompass.manage sync
```

The first command preserves administrator access, creates SCRAM logins, changes
ACLs/ownership, persists private profiles, runs migrations as the migrator and
grants runtime table access. Runtime credentials are generated locally. Repeating
provisioning reuses the existing private passwords; it does not rotate them.
Unexpected existing role attributes/memberships or schema objects cause refusal.
No source refresh is performed by provisioning, migrate or sync.

The original migration file is unchanged, including its checksum. Installing the
untrusted pgvector extension is an administrator bootstrap task; its existing
`CREATE EXTENSION IF NOT EXISTS` then succeeds during non-superuser migrations.
New application migrations must continue to use the migrator. Review new object
permissions explicitly rather than adding blanket default reader/writer grants.

Restart existing API/worker processes after changing credentials. For verification
without contacting a job source, start only `python -m jobcompass.serve`. A stale
corpus should continue to return readiness 503 with database availability true.
Normal `scripts/demo.sh` includes a refresh worker; do not use it merely for a
permission check when a source refresh is not intended.

## Container boundary

Compose mounts purpose-specific secret files. The API receives only its reader
password, the refresh worker its writer password, and Streamlit no database
configuration. Only DB/bootstrap receive administrator credentials. Bootstrap
provisions roles, migrates under the migration role and imports genuine cached
records under the writer role. Runtime services never load native `.env*` files.
See [the container runbook](CONTAINERS.md) for initialization and verification.

The CI overlay provisions these same roles in a newly created, disposable
`jobcompass_test` database. It does not start runtime ingestion or mount real
snapshots/model caches. The test runner has no administrator credential and no
external network route. See [CI isolation](CI.md).

## Recovery

Preserve administrator access and the separate private role credentials. For
container recovery, use the isolated backup/restore procedure in
[CONTAINERS.md](CONTAINERS.md). Never restore over the working database or drop its
volumes without explicit authorization. Test recovery in a separate project first.

Stop writers before schema upgrades. Prefer repairing the intended grants or
restoring a tested backup over reverting runtime services to superuser access.
No automatic destructive ownership/permission rollback is provided.

## Interview explanation

Authentication proves which login is connecting; SCRAM verifies a password without
storing plaintext passwords in PostgreSQL. Authorization decides what that login
may do through grants, ownership and memberships. Parameterized SQL prevents values
from changing query structure; it does not replace authorization. A reader without
write privileges limits damage even if unexpected SQL reaches the database.

The worker needs writes, not schema ownership. Migrations need object ownership,
not cluster-wide role/database creation. An administrator is reserved for bootstrap
and recovery. PUBLIC means every role; inherited or ownership privileges can defeat
an apparently restrictive grant list. Negative tests must attempt prohibited SQL
and confirm permission errors, not merely inspect configuration strings.
