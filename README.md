# JobCompass

A Python application for searching real remote jobs from the [Himalayas API](https://himalayas.app/docs/remote-jobs-api). It combines keyword and local semantic retrieval with country, salary and freshness filters, explainable match scores, source attribution and original application links.

**Stack:** FastAPI · Streamlit · PostgreSQL 16 / pgvector · MiniLM embeddings · Docker Compose · GitHub Actions

![JobCompass desktop search](docs/screenshots/jobcompass-review-desktop.png)

Historical local demo capture from 30 November 2026. Listings can expire; this image does not demonstrate current availability or later security changes.

## Architecture

```mermaid
flowchart LR
    Browser[Local browser] -->|127.0.0.1:8501| UI[Streamlit]
    UI -->|Internal HTTP| API[FastAPI: reader role]
    API -->|SELECT and vector queries| DB[(PostgreSQL + pgvector)]
    Worker[Refresh worker: writer role] -->|Permitted requests| Source[Himalayas API]
    Worker -->|Validate, normalize, upsert, embed| DB
    Worker --> Cache[(Job and model caches)]
    Cache -->|Read only| API
    Bootstrap[One-off provisioning and migrations] --> DB
```

The worker respects source cache limits and checks job status. Invalid expiry timestamps fail closed; expired or unverified jobs are excluded from recommendations. Separate database roles, mounted secrets, non-root containers and private networks limit runtime permissions. Only the frontend is exposed on host loopback.

## Run locally

Requires Docker with Compose and Python 3. From the repository root:

```bash
python3 scripts/container_setup.py
docker compose --env-file /dev/null build db bootstrap
docker compose --env-file /dev/null up -d
```

Open <http://127.0.0.1:8501>. The first permitted source refresh and model download may take time. No OpenAI key is required. Stop with `docker compose --env-file /dev/null stop`; keep the generated private credentials and named volumes.

See the [container runbook](docs/CONTAINERS.md) for readiness, cache reuse and recovery, and [environment configuration](docs/ENVIRONMENT.md) for native development.

## Verification and security status

The manager-accepted implementation is `79076d4b6387d45972fd3be50bed468e769a1a0a` (OPENSSL1). The publication update changes documentation only.

Actual local OPENSSL1 verification on 5 December 2026:

| Check | Result |
| --- | --- |
| ARM64, native Docker | 351 passed; 0 failed/errors/skipped; 1 warning |
| AMD64, emulated on ARM64 | 351 passed; 0 failed/errors/skipped; 1 warning |
| Database subset, each architecture | 46 real PostgreSQL/pgvector tests, including 38 permission tests |
| Disposable backup/restore and persistence | Historical 30 November pass on both architectures; not rerun for OPENSSL1, whose PostgreSQL image layers are unchanged |

Provider/model calls in regressions are mocked or blocked. These results do not establish live provider operation or recommendation quality. See the [accepted OPENSSL1 handoff](reports/OPENSSL1_HANDOFF.md).

**The accepted OPENSSL1 scans on 5 December 2026 still failed the container security gate:** 36 distinct HIGH/CRITICAL advisory IDs remained, representing 134 package-advisory occurrences per architecture, including two CRITICAL occurrences. The OpenSSL patch removed both targeted advisory IDs and six HIGH occurrences per architecture. These are dated local results; hosted outcomes are recorded separately in GitHub Actions. The separate [shadow-package finding](docs/security/JTP_JC_6D_SHADOW_NOTE.md) remains documented and unpatched. No advisory exception is approved. Source publication is not release-security approval or application deployment.

GitHub Actions runs locked tests, disposable PostgreSQL integration, lint, secret/dependency scans and the unchanged strict image gate. See the repository's Actions tab for actual hosted outcomes and [CI documentation](docs/CI.md) for commands and policy.

```bash
python3 ci/run_integration.py --platform linux/amd64
```

## Scope and attribution

- Local application with partial source coverage; no cloud deployment or application authentication.
- Optional OpenAI interpretation is unverified and has no external network route from the default containerized API.
- Historical Codex-authored relevance labels are unreviewed and rejected by the new evaluation fingerprint until reviewed; no recommendation-quality score is claimed. See [evaluation limitations](docs/EVALUATION.md).
- Job data is sourced from [Himalayas](https://himalayas.app); runtime job datasets, credentials, databases and model weights are not distributed with this repository. The screenshot is a historical UI illustration.
- No open-source license has been selected for the project. Dependencies and model artifacts retain their own licenses; public visibility does not grant a general reuse license. See [GitHub's licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository).
- Implementation was generated by Codex under the project owner's direction. See the [architecture and interview walkthrough](docs/INTERVIEW.md).

Existing public history is preserved; its [previously public workstation paths](docs/security/PUBLIC_HISTORY.md) are documented. Private development commits are excluded.
