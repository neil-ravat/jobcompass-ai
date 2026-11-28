# JobCompass — JTP-JC-6 Milestone Handoff Report

Date: 28 November 2026 (Asia/Kolkata)

**Status: CI configuration implemented and locally tested; sanitized source candidate
prepared. Container security gate FAILS on unresolved advisories. Hosted GitHub
Actions execution is NOT VERIFIED. Nothing was pushed or deployed.**

## 1. Planned requirements

Preserve the accepted 293-test application baseline, database roles, ingestion,
retrieval, worker supervision and recovery. Add locked installation, lint,
regression and real PostgreSQL/pgvector permission tests, Docker build/configuration
checks, secrets and dependency/image scans. Isolate CI from application data and
providers. Verify AMD64 separately from ARM64. Prepare a sanitized branch retaining
public history without importing private development commits. Stop before pushing.

## 2. Implementation and architecture

Two workflows implement three independent jobs:

| Workflow/job | Implemented behavior |
| --- | --- |
| `quality.yml`: quality | Python 3.14.10; locked uv install; Ruff correctness checks; actionlint; Compose security policy; publication-tree privacy audit; offline non-DB tests |
| `quality.yml`: source-security | Fully redacted Gitleaks over history reachable from HEAD; pip-audit of hash-locked dependencies; explicit evidence artifacts |
| `containers.yml`: linux-amd64 | Builds application/test targets; starts disposable PostgreSQL/pgvector; bootstraps test roles; runs every test and native dependency import checks; scans application and database images |

```mermaid
flowchart TD
    PR[Authorized future branch push / PR] --> Q[Locked install, lint and offline tests]
    PR --> S[Reachable-history secrets and dependency audits]
    PR --> C[Linux AMD64 application and test builds]
    C --> B[One-off bootstrap: ephemeral admin secret]
    B --> DB[(Disposable PostgreSQL / pgvector on tmpfs)]
    DB <--> T[Full tests: migration, writer and reader roles]
    C --> V[Trivy: application and PostgreSQL images]
    T --> A[JUnit and sanitized JSON evidence]
    V --> A
    T --> D[Remove only this random CI project]
```

The existing five-service application architecture is retained: Streamlit ->
FastAPI reader -> PostgreSQL/pgvector; one refresh writer; one-off administration
and migration bootstrap. CI starts only bootstrap, its own database and the test
runner. No refresh worker, real source snapshot or model cache is mounted in CI.

Workflow dependencies use full commit SHAs; downloaded tools use exact versions
and checked SHA-256 values. Permissions are `contents: read`, checkout credentials
are not persisted, and no workflow deploys, publishes an image or uses provider
keys. Artifacts allow only test XML and redacted security JSON, retained seven days.

## 3. Files and important functions

Created for this milestone:

- `.github/workflows/quality.yml`, `.github/workflows/containers.yml`.
- `ci/check_compose.py`: `violations(config)` rejects unsafe users, ports,
  privileges, network membership, secret scopes and runtime database roles.
- `ci/run_integration.py`: `main()` builds the selected architecture, creates
  isolated credentials/database, checks native imports and test counts, and cleans up.
- `ci/compose.yaml`: test-only tmpfs database, internal network, non-root test
  service and role-scoped password-file mounts.
- `ci/install_tools.py`, `ci/tools.json`: checksum-verified tool installation.
- `ci/check_publication.py`: current-tree private-file/path/contact checks.
- `ci/scan_images.py`: architecture-checked image scans, complete findings and a
  failing HIGH/CRITICAL policy, including findings without a listed fix.
- `tests/test_ci_policy.py`: 17 policy regression cases.
- `docs/CI.md`, `docs/CI_SECURITY_FINDINGS.md`, this handoff.

Updated `Dockerfile`, `compose.yaml`, `.dockerignore`, `.gitignore`,
`pyproject.toml`, `uv.lock`, `tests/conftest.py`, `README.md`, `AGENTS.md`,
`IMPLEMENTATION_PLAN.md` and environment/container/database-security documentation.
Removed unused imports in three application modules and two test modules for lint.
All pre-existing locked package versions remain unchanged; QA dependencies were added.

The public-base integration also imports the already accepted freshness/readiness,
database-role, bootstrap, worker and container implementation, its tests/scripts,
environment template and documentation. These are reviewed file changes, not new
JC6 recommendation behavior. The larger public-base diff therefore includes prior
accepted work. Compared with accepted 4B, frontend source is unchanged and the only
application-module changes are the three unused-import removals.

Historical milestone reports/directives were removed from the candidate tip and
the README was rewritten for publication. They remain in original/private history
and, where previously published, existing public history.

**No API endpoint, recommendation algorithm, production schema, database migration
or grant was added or changed by JC6.** Existing provisioning creates separate
test migration/writer/reader roles in `jobcompass_test`.

## 4. Actual tests and local command results

| Execution | Passed | Failed/errors | Skipped | Deselected | Warnings | Terminal result |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Accepted original baseline | 293 | 0 | 0 | 0 | 1 | `293 passed, 1 warning in 3.46s` |
| Candidate macOS ARM64 non-DB | 267 | 0 | 0 | 43 | 1 | `267 passed, 43 deselected, 1 warning in 3.69s` |
| Candidate Linux AMD64, emulated locally | 310 | 0 | 0 | 0 | 1 | `310 passed, 1 warning in 21.83s` |
| Candidate Linux ARM64, native locally | 310 | 0 | 0 | 0 | 1 | `310 passed, 1 warning in 6.25s` |

Each full container run includes **43 real database tests: 38 permission tests and
5 database/vector persistence/query tests**. Reader writes/DDL and writer
unnecessary privileges are denied; migrations, required writer operations and
reader SQL/vector operations pass. No integration test was silently skipped.
The warning is the existing Starlette/httpx TestClient deprecation.

Executed commands, from the candidate unless stated otherwise:

```bash
# Original accepted checkout, dedicated existing test DB:
.venv/bin/python -m pytest -q -ra

# Exact local CI interpreter/tool installation:
python3 ci/install_tools.py uv actionlint gitleaks trivy
UV_PYTHON_INSTALL_DIR="$PWD/data/ci/python" data/ci/tools/uv python install 3.14.10
UV_PYTHON_INSTALL_DIR="$PWD/data/ci/python" data/ci/tools/uv sync \
  --locked --python 3.14.10 --all-extras --group qa

.venv/bin/ruff check .
data/ci/tools/actionlint -shellcheck=""
docker compose --env-file /dev/null config --quiet
python3 ci/check_compose.py
python3 ci/check_publication.py
git diff --check

JOBCOMPASS_CI=1 PYTHON_DOTENV_DISABLED=1 HF_HUB_OFFLINE=1 \
  .venv/bin/python -m pytest -q -ra -m 'not database' \
  --junitxml=data/ci/reports/unit.xml
python3 ci/run_integration.py --platform linux/amd64
python3 ci/run_integration.py --platform linux/arm64

data/ci/tools/gitleaks git . --log-opts=HEAD --redact=100 \
  --report-format=json --report-path=data/ci/reports/gitleaks-final-history.json
data/ci/tools/uv export --locked --all-extras --group qa --no-emit-project \
  --format=requirements-txt -o data/ci/requirements.txt
data/ci/tools/uv run --locked --all-extras --group qa pip-audit \
  --require-hashes --disable-pip -r data/ci/requirements.txt \
  -f json -o data/ci/reports/dependencies.json
python3 ci/scan_images.py --platform linux/amd64
```

Lint, actionlint, Compose schema/policy, publication-tree and whitespace checks
passed. ShellCheck integration is explicitly disabled; no ShellCheck result is
claimed. Both application and test Docker targets built and executed for each
architecture. CPU ONNX Runtime, FastEmbed and psycopg import checks passed without
downloading weights. Docker client/server: 29.2.0; Compose: v5.0.2; engine: ARM64.

Isolation evidence: randomly named projects, ephemeral file-mounted passwords,
internal database network, no published ports, no production data/secret mounts,
tmpfs PostgreSQL storage and no external provider route. CI mode does not load
local `.env.test`. Fixtures mock source/LLM requests and embeddings. Tests use only
synthetic fixtures in the disposable DB, never fabricated application seeds.

Cleanup returned success and final inventory contained no CI containers/networks.
Compose emitted a redundant `Error while Stopping` diagnostic for the already
removed one-off test container on both runs; the container/network were removed.
The original five-service demo remained healthy; its database/volumes were not
replaced. No new browser/current-corpus or live-model evaluation is claimed here.

## 5. Security findings and remediation

- **Locked Python audit:** 86 packages; `No known vulnerabilities found`.
- **Gitleaks:** implementation checkpoint reachable history: 14 commits,
  `no leaks found`; fully redacted. Final documentation checkpoint must also pass
  the same scan before handoff. This is scanner evidence, not proof of no secrets.
- **Known-value audit:** 11 genuine local secret values checked in memory against
  93 candidate files; zero matches. No values were logged. Actual `.env`, model,
  database, cache and credential files remain excluded; `.env.example` uses safe
  blank/example configuration. Docker build inputs are allowlisted.
- **Compose policy:** passes; API/database have no published host ports, frontend
  loopback only, non-root users, restricted capabilities and scoped secret mounts.
- **Image gate:** FAIL, exit 1. Findings were not suppressed or downgraded.

Final Trivy 0.76.2 Linux AMD64 results (package/advisory occurrences):

| Image | Critical | High | Medium | Low | Unknown | Unique advisory IDs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Application | 0 | 54 | 79 | 81 | 15 | 102 |
| PostgreSQL/pgvector | 4 | 141 | 243 | 204 | 34 | 265 |

The app has one HIGH occurrence with a listed fix and 53 without. PostgreSQL has
32 HIGH/CRITICAL occurrences with listed fixes and 113 without. Counts do not prove
exploitation or applicability; vendor/call-path review is still necessary.

Remediation completed: updated pinned uv build tooling to 0.13.10 and removed
unused global pip, uv and build caches from the final application filesystem.
This removed the initial application CRITICAL and ten HIGH occurrences. Final
application findings are OS packages, not Python dependency findings.

Remaining priorities: PostgreSQL's four CRITICAL advisories (SQLite, libxml2,
zlib/MiniZip and Go in gosu); available OS fixes including application libzstd1;
vendor/context review of unfixed findings. See `docs/CI_SECURITY_FINDINGS.md` for
exact advisories, package versions, fix evidence and primary-source links.
No blanket ignore, `continue-on-error` security bypass or broad database replacement
was used to make the scan green. ARM64's final image advisory inventory was not
separately rescanned; do not infer it from AMD64 results.

## 6. Publication checkpoint and privacy

- Candidate branch: `codex/jtp-jc-6-publication`.
- Public main base: `4cac28ed9b56bb2c65fd2bb93a9550155307926b`, verified against
  remote main using a read-only query.
- Implementation checkpoint: `d13dabb69356da323416bd2eb17cb601754abeb9`.
- Original private checkpoint preserved: `2af8159039b8efb9b2b62de08d2abe0f1000fa30`
  on `codex/jtp-jc-4b-containers`; it is **not an ancestor** of the candidate.
- Separate worktree: `data/ci-publication` relative to the original checkout.
  Original checkout remains clean. Only reviewed file changes were imported.

The candidate starts directly at public main. No private JTP commits, refs, real
credentials or runtime data are included. Current-tree privacy checks pass.
**Eight Markdown files in already public base history contain workstation paths.**
Existing public history was preserved as required; the sanitized tip does not erase
those old versions. Their removal would require separately authorized remediation.

Publication strategy: after advisory review/remediation and explicit authorization,
push only the sanitized candidate branch as an ordinary branch/PR; preserve main
and original private checkpoints. Do not push all refs/tags or force-push.
No remote mutation, branch protection change, CI dispatch or deployment occurred.

## 7. Limitations, fixes and tradeoffs

- Hosted Actions run inventory was actually queried: `total_count: 0`, no latest
  run. Hosted CI cannot be accepted from local workflow validation.
- Target runner is Ubuntu 24.04 x64. Local AMD64 passed under Docker Desktop
  emulation, not native hosted hardware. ARM64 passed natively; neither establishes
  untested Python/OS/platform support. Native GitHub AMD64 remains unverified.
- CI model inference is mocked; SQL vector operations and native imports are real.
  Model downloads, paid providers, real listings and source refreshes are excluded.
- The initial harness lost JUnit output in container tmpfs after process exit;
  a private temporary results bind now preserves it before cleanup. Final runs pass.
- Initial PostgreSQL scan selected a locally cached ARM64 image for an AMD64
  request. Architecture checking detected it; registry/platform selection now
  yields verified AMD64 results.
- QA uses modest correctness lint without a broad reformat. Security gates remain
  failing on known image findings rather than hiding them behind passing tests.
- Existing historical relevance judgments remain fingerprint-bound,
  Codex-authored and **unreviewed**. No retrieval metrics or corpus counts were
  recalculated for this milestone.

## 8. Authorship and interview concepts

All JC6 code, tests, workflow configuration and documentation were generated by
Codex under user direction. The user independently implemented no code in this
milestone. Existing implementation was preserved and imported as described above.

Concepts to understand later: CI versus deployment; locked dependencies and
immutable action pins; PR trust boundaries; authentication versus role authorization;
disposable test databases; internal networks and secret mounts; unit mocks versus
real SQL integration; architecture emulation versus native execution; scanner
severity versus exploitability; artifact privacy; Git ancestry versus current-tree
sanitization. No learner assessment blocked implementation.

## 9. Recommended next single milestone

**JTP-JC-6A — Container Advisory Remediation and Review.** First review the pinned
PostgreSQL image's four CRITICAL advisories and supported fixes; prepare the
smallest compatible base/derived-image update, then rerun both-architecture tests
and scans. Record any proposed advisory-specific exception with rationale, owner
and expiry for independent review. Do not silently weaken the gate.

After that, obtain explicit publication authorization, publish only the sanitized
branch and inspect actual hosted jobs/artifacts on its exact commit. No next
milestone, push or hosted run was started by this handoff.

## Evidence Needed for Verification

- Independent review of implementation checkpoint and this report; confirm the
  final documentation commit, clean working trees and intended branch ancestry.
- Local raw evidence: `data/ci/reports/{local-amd64.txt,local-arm64.txt,unit.txt}`,
  `pytest-*.xml`, `integration-*.json`, build logs, `dependencies.json`, redacted
  Gitleaks reports, `trivy-*.json`, `security-counts.json` and hosted-run inventory.
  These remain ignored; inspect before sharing raw local logs because they can
  contain workstation paths. Original baseline log is in the original checkout's
  `data/evidence/jtp-jc-6/baseline.txt`.
- Review unresolved container findings and demonstrate remediation or narrowly
  justified, explicitly reviewed exceptions; scanner execution alone is insufficient.
- Actual native GitHub Actions run URL, exact SHA, job results and allowed artifacts
  after explicit publication authorization. None exists for this candidate yet.
- Independent live model/browser/corpus validation if required for release; CI's
  offline tests do not replace those checks. No further feature milestone began.
