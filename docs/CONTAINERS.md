# Secure local containers — JTP-JC-4B

This is a local Compose application, not a remote deployment. Native `.env`
profiles and the native database remain separate. Run commands from the repository
root. Docker must be running; Python 3 is needed for the setup helper. An OpenAI
key is not needed. No provider credential is mounted by default.

## Architecture

```mermaid
flowchart LR
  Browser[Browser on host] -->|127.0.0.1:8501| UI[Streamlit / UID 10001]
  UI -->|web network / http://api:8000| API[FastAPI / reader / UID 10001]
  API -->|database network / SELECT| DB[(PostgreSQL 16 + pgvector)]
  Worker[Refresh worker / writer / UID 10001] -->|SELECT INSERT UPDATE| DB
  Worker -->|source network / cached permitted HTTP| Himalayas[Himalayas API]
  Bootstrap[One-off bootstrap / UID 10001] -->|admin provisions roles and extension| DB
  Bootstrap -->|migration role owns schema objects| DB
  Secrets[Private host secret files] --> Bootstrap
  Secrets --> Worker
  Secrets --> API
  Secrets --> DB
  Jobs[(job_data volume)] --- Worker
  Models[(model_cache volume)] --- Worker
  Jobs -. read only .-> API
  Models -. read only .-> API
  DB --- Storage[(postgres_data volume)]
```

`web` and `database` are internal networks. The frontend also joins `edge` for
host loopback ingress; the worker alone joins `source` for outbound API/model
access. The API has no Internet egress in this default stack. No backend or
PostgreSQL host port is published. Network isolation is not application user
authentication; this configuration is for a single trusted local machine.

This also blocks outbound OpenAI calls from the optional LLM endpoint. Supplying
an OpenAI key alone cannot enable that endpoint in the default Compose API:
neither of its networks provides an external route, and no provider key is
mounted there by default. Missing-key behavior remains safe; a live provider call
is unverified. Core keyword and local semantic retrieval need no OpenAI access.
Do not attach the API to the worker's outbound network to work around this limit.

| Service | Database identity / authority | Secret mounts | Persistent access |
| --- | --- | --- | --- |
| db | Existing cluster administrator; OS UID/GID 999 | admin only | PostgreSQL volume |
| bootstrap | Admin provisions; migrate applies checksummed SQL; writer imports optional real cache | all four, only during bootstrap | job and model volumes |
| api | reader: SELECT on jobs, source_snapshots, job_embeddings | reader only | job/model volumes read only |
| refresh | writer: SELECT/INSERT/UPDATE on those three tables | writer only | job/model volumes read/write |
| frontend | None; backend HTTP URL only | none | none |

Reader and writer have no DELETE, TRUNCATE, DDL, temporary-table, role-management,
database-creation or migration-ledger access. Migration owns the four application
tables and can CREATE in `public`; it is not a superuser. PUBLIC database/schema
privileges are removed by the existing provisioning module. Administrative
ownership/access are preserved. SQL parameters, SCRAM and pgvector behavior are
unchanged. See [the role audit](DATABASE_SECURITY.md).

## Start a fresh stack

```bash
python3 scripts/container_setup.py
# If a genuine existing JobCompass cache is available, reuse it instead:
# python3 scripts/container_setup.py --seed-from data

docker compose --env-file /dev/null config --quiet
docker compose --env-file /dev/null build db bootstrap
docker compose --env-file /dev/null up -d
docker compose --env-file /dev/null ps -a
```

Open <http://127.0.0.1:8501>. If another local application uses that port, set
`JOBCOMPASS_FRONTEND_PORT=8511` on **every** Compose command, or put that one
non-sensitive setting in a separate ignored env file and consistently use
`--env-file` with that file. Verification used project `jobcompass-jc4b`, port
8511, and separate named volumes. Always preserve the same `-p` project name and
secret directory when restarting a stack.

The helper generates four independent random secrets once and never rotates
existing files. The secret directory is mode 0700. Files are mode 0444 because
local Compose bind-mounted secrets retain host ownership/modes and must be
readable by the non-root container UID; the private parent directory prevents
other host users traversing to them. Mounts inside containers are read only.
Docker administrators can still read secrets. Protect the Docker daemon and the
host account. This is local file injection, not an encrypted secret manager.

Keep `data/container-secrets` backed up privately together with the database.
Changing/deleting a secret file does **not** change an existing database role's
password. Recover the original file or rotate deliberately with administrator
access; bootstrap refuses to silently rotate existing roles. Native `.env*`
files are not read by Compose (`--env-file /dev/null`) or copied into images.
Never use `docker compose config` without `--quiet` when experimenting with
credential overrides; never put passwords into connection URLs or CLI arguments.

The first DB initialization enables SCRAM for both local and host connections.
Bootstrap creates roles and pgvector, migrates as the non-superuser migrator,
then applies runtime ACLs. Migration failures prevent API/worker startup.
Optional seed files are copied only when missing, with their original source
and verification timestamps. A cached embedding index is imported only if its
model, dimensions and content fingerprints match the snapshot. Model directory
copy is atomic. No sample application jobs are generated.

With no seed, the worker obtains the real permitted feed and model; readiness
stays false until usable jobs/index/model exist. This no-seed network path uses
the existing ingestion/model implementation; this milestone's live verification
reused genuine local caches to avoid an unnecessary feed/model download.

Bootstrap is repeatable: completed migrations are checksummed and skipped;
existing role attributes are checked. When an active writer holds the data lock,
bootstrap skips cache persistence rather than competing with it. For **schema
upgrades**, stop the worker before running bootstrap, then restart it. Idempotent
bootstrap does not promise zero-downtime migrations.

## Readiness and supervision

```bash
docker compose --env-file /dev/null exec api python -m jobcompass.container_health api
docker compose --env-file /dev/null exec api python -m jobcompass.container_health lexical
docker compose --env-file /dev/null exec api python -m jobcompass.container_health semantic
docker compose --env-file /dev/null exec refresh cat /data/latest-ingestion-report.json
docker compose --env-file /dev/null exec refresh cat /data/worker-heartbeat.json
```

Process probes and capability probes are different. `/health` returns 200 while
the API process can answer; `/ready` and `/ready?capability=semantic` return 503
when the DB, job freshness or required model/index cannot serve requests.
Frontend health checks its Streamlit process, not successful job retrieval.
Worker heartbeat is updated every 20 seconds by a separate thread and becomes
unhealthy after 90 seconds; its last-run report records ingestion/DB/index results
and HTTP counts. A heartbeat can remain healthy during database/source failure:
inspect the last-run report and API readiness for actual delivery capability.

All long-running services use `unless-stopped`; bootstrap uses no restart loop.
A process crash restarts its container. Docker does not restart a container solely
because its health check is unhealthy. The worker handles errors in its loop and
retries on its next interval (default 300 seconds), honoring longer Retry-After
values. Manual Docker stops/kills need an explicit start; they are not a suitable
simulation of a crashing application process.

An OS advisory file lock covers the worker lifetime and manual ingest/sync/embed
operations. A second writer on the same shared data directory exits with
`WriterBusy`. The OS releases the lock after process death. This is local-volume
coordination, not a distributed/NFS scheduler; separate data directories are
separate ingestion domains. Do not run the native and container workers against
independent caches for the same source during a demo.

The daily feed cache, ten-minute status TTL, pacing, Retry-After handling,
attribution and expiry rules are preserved. Restarts do not invalidate these
caches. Do not delete snapshots to force a refresh. Readiness naturally degrades
when verification ages; let the worker perform the next permitted refresh.

## Tests and inspection

```bash
uv run --locked --all-extras --offline python -m pytest -q -ra
# Native SQL tests require the dedicated .env.test from JTP-JC-4A.
docker build --target test -t jobcompass-test:jc6a .
python3 scripts/container_database_tests.py --project jobcompass-jc4b --env-file /dev/null
# Complete Linux suite, using the same isolated jobcompass_test database:
python3 scripts/container_database_tests.py --project jobcompass-jc4b --env-file /dev/null --full
python3 scripts/container_inspect.py --project jobcompass-jc4b
uv run --locked --all-extras --offline python scripts/smoke_frontend.py \
  --url http://127.0.0.1:8511 --api-container jobcompass-jc4b-api-1 \
  --output data/evidence/container-browser
```

Use the same project/env file you used to start the stack. Permission tests create
and truncate **only** `jobcompass_test`, use distinct test roles, and never mount
an admin secret into the test runner. Browser checks require installed Chrome and
genuine currently verified jobs. Internal API comparison uses `docker exec`,
without exposing its port. Reports contain identities/counts/digests, no passwords.

## Backup, restore and rollback

Use a private ignored directory and `umask 077`. Back up the actual main database
in a custom-format dump. `pg_dump` does not include role password verifiers.
Read the credential **inside the administration container**, never interpolate
it on the host command line or print it:

```bash
umask 077
mkdir -p data/backups
docker compose --env-file /dev/null exec -T db sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_admin)"; export PGPASSWORD; exec pg_dump -h 127.0.0.1 -U jobcompass -d jobcompass -Fc --no-password' \
  > data/backups/jobcompass.dump
```

Rehearse restore into a **new separate project/volume**. Inventory volumes first;
choose an unused project name. Reuse the correct private secret directory:

```bash
docker compose -p jobcompass-restore --env-file /dev/null up -d db
# Wait for db health, then initialize roles/schema without importing a cache:
docker compose -p jobcompass-restore --env-file /dev/null run --rm --no-deps \
  -e JOBCOMPASS_SEED_DIR=/empty bootstrap
# This target must be the disposable restore project, NEVER the working DB:
docker compose -p jobcompass-restore --env-file /dev/null exec -T db sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_admin)"; export PGPASSWORD; exec pg_restore -h 127.0.0.1 -U jobcompass -d jobcompass --clean --if-exists --exit-on-error --no-password' \
  < data/backups/jobcompass.dump
```

Verify counts, full record and vector digests, role attributes/ACLs and reader
queries before considering a recovery. The milestone rehearsed this against
`jobcompass-jc4b-restore`, then stopped it and retained its volumes. A database dump
is not a backup of the job/status cache, model volume or secret files; retain those
privately too. For application rollback, stop services, preserve these volumes
and secrets, and use the prior known image/config in a separate checkout. No new
SQL migration was introduced by 4B. Do not run `down -v`, drop working databases,
remove old credentials or rewrite Git history as part of rollback.

For a controlled recovery test in a disposable stack, stop only its `db`, check
both readiness probes fail, wait for a structured worker DB error, restart `db`,
and wait for the next normal worker retry. Check cached-record/vector hashes
and request counts before/after. For a process-crash test, kill the PID reported
by the heartbeat **inside that worker container**, then verify its restart count
and lock reacquisition. Never apply these drills to an unrelated project.

## Tested image pins and publication boundary

JTP-JC-6A derives `jobcompass-db:jc6a` from the pinned PostgreSQL image below.
Build **both** `db` and `bootstrap` before starting the candidate. The application
tag is `jobcompass-app:jc6a`; existing `jc4b` images and running volumes are preserved.
The database keeps PostgreSQL 16.16, pgvector 0.8.7, Bookworm libc/ICU and all required
PostgreSQL libraries. It applies exact supported PAM/Zstandard fixes and removes
unused SQLite/GPG tools and gosu. The derived DB defaults to UID/GID 999; root
startup through gosu is deliberately unsupported. See [remediation and residual
findings](CI_SECURITY_FINDINGS.md). No database major-version or collation change
is intended; the rehearsal compares actual collation metadata and effective ACLs.

A source-free local recovery drill uses a **copy of a genuine, still-current cache**
including existing model weights. It creates random projects and separate volumes,
restores a legacy-image dump into the patched image, exercises readiness/worker
failure and recovery, and removes only its own disposable resources:

```bash
python3 scripts/rehearse_container_recovery.py --seed data/private-seed --platform linux/arm64
```

Build the architecture-specific images first with `ci/run_integration.py`. The
rehearsal never refreshes sources and blocks worker egress; stale seed data can
correctly prevent positive readiness acceptance. Do not alter timestamps to force
a pass. Raw evidence and dumps remain private under ignored `data/security-jc6a`.


- Python 3.14.10, `python:3.14-slim` pinned to
  `sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604`.
- uv 0.13.10 build tooling pinned to
  `sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f`.
  The final application image removes uv and its build cache.
- PostgreSQL 16.16 / pgvector 0.8.7 pinned to
  `sha256:484e838076e04939d27d3e176e91c86eea96236126023be8d3059761122e579f`.
- Docker Engine 29.2.0, Compose v5.0.2, Docker Desktop 4.60.1; Linux ARM64.
  JTP-JC-6 also exercises Linux AMD64 under local emulation; hosted execution
  remains unverified. Dependencies remain locked in `uv.lock`. See [CI](CI.md).

Every service runs non-root, with a read-only root filesystem, dropped Linux
capabilities and `no-new-privileges`; writable state uses named volumes or tmpfs.
The Docker build context is an allowlist. Tests are copied only into a separate
test target. Model weights, secrets, dumps, logs, `.git` and `.env*` are excluded.

The integration candidate is based on existing public main and imports reviewed
source files without merging private development commits. Its tip is sanitized;
older public history still contains historical workstation paths. Original local
checkpoints and public ancestry are preserved. Do not push, force-push or rewrite
history without explicit authorization. See [publication review](CI.md).

For later study: authentication proves a role's identity (SCRAM); authorization
limits its SQL operations (grants/ownership). OS non-root, database least privilege,
network isolation and secret-file scoping address different boundaries. Liveness
means a process can respond, readiness means it can serve the requested capability,
and idempotence means repeating bootstrap produces a valid final state. Atomic
cache writes, transactions, a writer lock, retry policy and tested backups protect
different failure cases; none substitutes for the others.
