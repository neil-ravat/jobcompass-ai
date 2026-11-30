# JobCompass — IRC1 Independent Review Correction Handoff

Date: 30 November 2026 (Asia/Kolkata).

**Both reproduced correctness gaps are corrected and locally regression-tested.
Security release gate remains FAIL; no push or deployment occurred.**

## Requirements and implemented behavior

- Distinguish absent expiry from malformed source expiry and fail closed. New
  records retain `expiry_state`; the shared classifier also handles legacy
  diagnostics/provenance. Ingestion withholds malformed-expiry jobs and observes
  the existing retry TTL. A valid later response restores eligibility.
- Separate evaluation validity from embedding reuse. Versioned fingerprints cover
  eligibility, salary, expiry, status, full ranking content and tie-break inputs.
  Labels also bind the evaluation clock. Both retrieval modes reject mismatches
  before measuring. The embedding hash and cache behavior remain unchanged.
- Document the default API's lack of external OpenAI routing. Preserve isolation,
  safe missing-key behavior and all existing container/security policies.
- Add a README architecture diagram, representative real-job screenshot and
  actual verification results. No replacement relevance labels were generated.

## Changed files and interfaces

| Files | Change |
| --- | --- |
| `jobcompass/models.py`, `jobcompass/normalize.py` | `Job.expiry_state`; `normalize_job()` retains missing/valid/invalid distinction |
| `jobcompass/freshness.py` | `expiry_is_invalid()` and fail-closed `classify_job_freshness()` |
| `jobcompass/ingest.py` | Withholding, diagnostic reporting and inactive persistence of invalid jobs |
| `jobcompass/database.py` | `upsert_snapshot()` derives the new field for legacy inputs without weakening other provenance checks |
| `jobcompass/evaluate.py` | `evaluation_fingerprint()`, version 1 contract and snapshot-time binding |
| `tests/test_normalize.py`, `tests/test_ingest.py`, `tests/test_api.py` | Malformed/missing expiry, legacy API/readiness behavior and TTL recovery regressions |
| `tests/test_database.py`, `tests/test_evaluate.py`, `tests/test_worker.py` | Real SQL compatibility, label invalidation and unchanged vector reuse |
| `README.md`, `docs/EVALUATION.md`, `docs/CONTAINERS.md`, `docs/ENVIRONMENT.md` | Architecture, verification, fingerprint review procedure and OpenAI/network clarification |
| `docs/screenshots/jobcompass-review-desktop.png` | Reused representative 30 November local-demo capture |
| `IMPLEMENTATION_PLAN.md`, `reports/IRC1_HANDOFF.md` | Bounded scope and this handoff |

No new endpoints, database tables, migrations, grants, environment settings or
dependencies. `/jobs`, `/recommendations`, `/search` and readiness retain their
existing contracts; invalid records are withheld by their shared filtering path.
`expiry_state` lives in the existing JSON/JSONB record. Frontend, Compose,
Dockerfiles, workflow security policy, `uv.lock` and real relevance labels are
unchanged from review base `3a9829dba659523e15a12f883ab996ae12811c63`.

The final candidate commit is recorded after committing this report in the
accompanying changes-only bundle's `VERIFICATION_MANIFEST.json` and
`FINAL_COMMIT.txt`. Original public ancestry and private checkpoints are preserved.

## Actual execution and evidence

Before the fixes, two focused regressions reproduced the manager's findings:
**2 failed in 0.17s**. One classified malformed expiry as current; the other failed
to reject salary changes under the embedding-hash label contract. This expected
red result is retained separately from the final passing evidence.

Final commands and results:

```bash
JOBCOMPASS_CI=1 PYTHON_DOTENV_DISABLED=1 .venv/bin/python -m pytest -q -ra \
  tests/test_normalize.py tests/test_freshness.py tests/test_ingest.py \
  tests/test_evaluate.py tests/test_api.py tests/test_worker.py tests/test_semantic.py \
  --junitxml=data/review-corrections/targeted.xml
# 144 passed, 1 warning in 0.79s

python3 ci/run_integration.py --platform linux/arm64
# 351 passed, 1 warning in 4.31s

python3 ci/run_integration.py --platform linux/amd64
# 351 passed, 1 warning in 23.52s

.venv/bin/ruff check .
# All checks passed!
git diff --check
# Exit 0, no output
python3 ci/check_compose.py
# Compose policy passed: non-root, private DB/API, scoped secrets and restricted containers
```

Each full run: **351 passed, 0 failed, 0 errors, 0 skipped, 1 warning**; the 310-test
baseline grows by 41 cases. Each includes **46 real PostgreSQL/pgvector tests,
including all 38 permission tests**. The existing Starlette/httpx deprecation is
the only warning. Timings are pytest elapsed times, not build durations.

ARM64 ran natively on local Docker; AMD64 ran under emulation on the ARM64 host.
Both application/test/database images built successfully. Bootstrap created
least-privilege roles and applied the existing migration in a fresh disposable
`jobcompass_test` database. The tests used an internal network and ephemeral
secrets, then removed only their own resources. The working application database
and its volumes were not touched.

Provider responses, query vectors/model I/O and optional LLM calls are mocked or
blocked in these tests. SQL persistence, pgvector queries and permissions are
real. FastAPI TestClient regression coverage is actual in-process API execution,
not a live-source or newly deployed demo claim. No new browser run was necessary
for these backend corrections: the screenshot is reused from the previously
verified demo, whose frontend matches this tree, and is explicitly historical
relative to these changes. The manager's independent 238-test result remains a
comparison figure from a limited environment, not this run's result.

The changes-only bundle includes terminal output, JUnit XML, per-platform image
identities/integration summaries, the prior red reproduction, quality checks and
checksums. Local paths/JUnit hostnames are removed with transformations recorded;
test outcomes and durations are retained.

## Decisions, limitations and rollback

The additive marker preserves evidence instead of rejecting the whole listing or
mistaking invalid input for absence. Legacy read checks give immediate protection;
SQL import upgrades the derived marker without rewriting existing data in place.
Separate fingerprints avoid unnecessary model work while invalidating unsafe
evaluation labels. Conservative invalidation may require review even when one
query's output would not change; correctness takes precedence over metric reuse.

- Historical real relevance judgments remain Codex-authored and **unreviewed**.
  The old label file now fails the new contract; no revised real-corpus metrics
  are claimed. Independent review must precede any replacement labels.
- No source refresh, real provider call, model download, live demo upgrade or
  backup/restore drill was performed for these corrections. Existing application
  behavior outside the corrections and prior recovery evidence are preserved.
- Hosted GitHub Actions and optional live OpenAI behavior remain unverified.
  The default container API cannot reach OpenAI and receives no provider key.
- Vulnerability remediation was not repeated. The last JC6A scan remains failing:
  per architecture, application 0 critical/53 high; PostgreSQL 2 critical/104 high;
  40 distinct combined HIGH/CRITICAL advisory IDs. These are historical findings,
  not a new scan of the corrected image. No exception or ignore was introduced.
- No credentials, private history, runtime DB/cache/model files or private logs
  belong in the changes-only bundle. Original public history still has previously
  documented paths; it was not rewritten or pushed.

No SQL migration rollback is needed. Keep existing data, caches and secrets.
Reverting to the prior application commit would restore both correctness defects
and is not recommended; review this patch or correct it forward instead.

## Authorship, interview concepts and next task

All implementation, tests and documentation here were Codex-generated following
the manager's independent findings. No independently user-written code is claimed.
Useful interview concepts: absent versus invalid data, fail-closed validation,
provenance checks, backward-compatible JSON evolution, separate cache keys and
evaluation fingerprints, explicit clocks, hermetic tests versus real SQL tests,
and network isolation versus credential configuration.

**Next single task: independent review of IRC1 and reproduction of its targeted
and isolated integration tests.** No feature milestone is started. A later
authorized evaluation task must review real labels against a captured corpus;
publication/hosted CI still requires separate authorization and security review.

## Evidence Needed for Verification

Check the delta manifest against the final candidate commit and review base,
reproduce both bug regressions, and inspect all 351 JUnit cases plus the 46 real
SQL cases per platform. Confirm historical labels are rejected and the embedding
hash is unchanged. Independently review relevance judgments and residual security
findings before claiming retrieval quality or release readiness. Hosted CI and
live optional-provider execution have no new evidence in this handoff.
