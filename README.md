# JobCompass

JobCompass searches real remote job listings from the permitted Himalayas API.
It combines keyword ranking and local semantic retrieval, explains matches, and
preserves source attribution and original application links. A Streamlit frontend
calls FastAPI; PostgreSQL with pgvector stores jobs and embeddings.

![JobCompass desktop search with real Himalayas listings](docs/screenshots/jobcompass-review-desktop.png)

Representative capture from the accepted local demo on 30 November 2026. The
frontend matches this source tree; the screenshot predates the review corrections
and is not evidence of their runtime execution. Listings and availability change.

## Architecture

```mermaid
flowchart LR
    Browser[Local browser] -->|127.0.0.1:8501 only| UI[Streamlit frontend]
    UI -->|HTTP over internal web network| API[FastAPI: reader role]
    API -->|SELECT and vector queries| DB[(PostgreSQL 16 + pgvector)]
    Worker[Refresh worker: writer role] -->|Permitted requests and cache TTLs| Source[Himalayas API]
    Worker -->|Normalize, verify, upsert, embed| DB
    Worker --> Cache[(Job and local model caches)]
    Cache -->|Read only| API
    Bootstrap[One-off provisioning and migrations] -->|Admin setup, then migration role| DB
```

Jobs pass source validation, freshness and eligibility filters before ranking.
Keyword scores are explainable; hybrid search combines lexical and local vector
scores. Separate database roles, scoped secret mounts, non-root containers and
private networks limit runtime authority. The API has **no external network
route**, including for optional OpenAI calls. No OpenAI key is needed for core
retrieval. See the [five-service runbook](docs/CONTAINERS.md).

## Run locally with Docker

Requires Docker with Compose, Python 3 and an available loopback port 8501.
From the repository root:

```bash
python3 scripts/container_setup.py
docker compose --env-file /dev/null build db bootstrap
docker compose --env-file /dev/null up -d
```

Open <http://127.0.0.1:8501>. Only the frontend is published to the host; the API
and database use private networks. Initialization creates separate migration,
writer and reader roles. Credentials are generated locally and mounted only into
the services that need them. No OpenAI key is required.

The first real ingestion/model initialization may take time. The worker respects
feed/status caching and rate limits; expired or unverified jobs are not served.
If you already have a genuine JobCompass snapshot/model cache, use
`python3 scripts/container_setup.py --seed-from data` to reuse it. Never invent
job data or delete caches to force a source refresh.

```bash
docker compose --env-file /dev/null exec api python -m jobcompass.container_health lexical
docker compose --env-file /dev/null exec api python -m jobcompass.container_health semantic
docker compose --env-file /dev/null stop
```

Keep the private secret files and named volumes when stopping. See the
[container runbook](docs/CONTAINERS.md) for alternate ports, recovery and backup
restoration. [Environment configuration](docs/ENVIRONMENT.md) and
[database permissions](docs/DATABASE_SECURITY.md) cover native development.

## Automated checks

```bash
uv sync --locked --all-extras --group qa
uv run --locked --group qa ruff check .
uv run --locked --all-extras --group qa python -m pytest -q -ra -m 'not database'
python3 ci/check_compose.py
python3 ci/run_integration.py --platform linux/amd64
```

The integration command builds images, generates ephemeral credentials, runs the
full suite against a disposable PostgreSQL/pgvector database, verifies permission
tests were executed and cleans up only its own resources. It does not start the
refresh worker, load local database credentials, download a model or call providers.

Actual correction verification on 30 November 2026:

| Check | Result | Evidence scope |
| --- | --- | --- |
| Linux ARM64 full regression | 351 passed; 0 failed/errors/skipped; 1 warning | Native local Docker execution |
| Linux AMD64 full regression | 351 passed; 0 failed/errors/skipped; 1 warning | Local emulation on ARM64; no hosted runner claim |
| PostgreSQL integration subset | 46 passed, including all 38 permission tests | Real disposable PostgreSQL/pgvector; synthetic test records |
| Focused correction/API regressions | 144 passed; 1 warning | Offline tests, FastAPI TestClient, mocked source/model I/O |

The warning is the existing Starlette/httpx deprecation. These checks cover
malformed expiry, legacy JSON/SQL records, retry boundaries, evaluation-label
invalidation and embedding reuse. They do not establish live provider behavior,
independently reviewed relevance quality or hosted CI execution.
See the [correction handoff](reports/IRC1_HANDOFF.md) for commands and limitations.

GitHub Actions configuration adds secret scanning, dependency audits and container
advisory checks. **Hosted execution is not yet verified. The image advisory gate currently fails;
see [remaining security findings](docs/CI_SECURITY_FINDINGS.md) and the
[JTP-JC-6A assessment](reports/JTP_JC_6A_HANDOFF.md).** Local validation is not
a GitHub Actions run. See [CI and security gates](docs/CI.md) and the
[JTP-JC-6 handoff](reports/JTP_JC_6_HANDOFF.md) for exact results and limitations.

## Scope and limitations

- Local, single-writer application; no cloud deployment or application authentication.
- Source coverage is a bounded partial feed. Real listings can expire or close.
- Semantic retrieval uses local MiniLM embeddings; optional LLM query interpretation
  has safe missing-key behavior. Live OpenAI calls are unverified and unavailable
  from the default isolated container API, even if a key exists on the host.
- Relevance judgments in `evaluations/real_jobs.json` are historical,
  Codex-authored and **not independently reviewed**. They use the former embedding
  hash contract and are now rejected until independently reviewed against the
  [new evaluation fingerprint and snapshot clock](docs/EVALUATION.md). No
  replacement labels or revised real-corpus quality scores have been fabricated.
- The new source tree is sanitized; existing public Git history is preserved and
  may contain historical workstation paths. No private JTP commits were merged.

[Himalayas API documentation](https://himalayas.app/docs/remote-jobs-api) ·
[Architecture and interview walkthrough](docs/INTERVIEW.md)

Implementation was generated by Codex under the project owner's direction.
