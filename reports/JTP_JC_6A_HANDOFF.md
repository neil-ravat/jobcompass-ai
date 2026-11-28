# JobCompass — JTP-JC-6A Milestone Handoff Report

Date: 29 November 2026 (Asia/Kolkata); image scans and regressions executed
28 November, with final recovery/audit work continuing into 29 November.

**Decision: bounded remediation and local functional verification complete.
Release-security gate remains FAIL. No residual risk was approved. Hosted CI is
unverified. No branch/image was pushed and no deployment occurred.**

## 1. Requirements and implemented behavior

Reviewed the recorded application and PostgreSQL image advisories, prioritized
four critical findings and 33 fixable HIGH/CRITICAL package occurrences, applied
supported fixes, and tested/scanned AMD64 and ARM64 separately. Preserved the
310-test suite, five-service architecture, PostgreSQL major version, roles, SCRAM,
private networking, source caches, retrieval and frontend. Rehearsed restore and
recovery using disposable resources and genuine cached data. Audited the sanitized
candidate without importing private Git history or publishing anything.

Implemented:

- A digest-based derived PostgreSQL image with supported PAM/Zstandard patches,
  unused SQLite/GPG dependencies removed, and gosu removed because the database
  already starts as UID 999. Root startup through gosu is intentionally unsupported.
- A supported application-image Zstandard patch; no Python dependency upgrades.
- Architecture-specific DB builds/scans in the existing CI harness, immutable
  image-ID evidence, and explicit requirements for 310 tests/43 DB tests/38
  permission tests. The HIGH/CRITICAL failure policy is unchanged.
- A local, source-free recovery rehearsal with random projects, new volumes,
  ephemeral credentials, a legacy-to-patched logical restore, capability probes,
  persistence comparison, worker failure/recovery and supervised restart.
- Deduplicated residual-advisory and separate public-history privacy records.

No application endpoint, schema migration, production grant, ingestion algorithm,
recommendation algorithm or frontend behavior was changed. `jobcompass/`,
`frontend/`, `tests/`, `migrations/`, `pyproject.toml` and `uv.lock` are unchanged
from the accepted JC6 checkpoint.

## 2. Before-and-after security results

Trivy 0.76.2 scans were executed independently for both architectures. The
following counts match on AMD64 and ARM64; each row is **per architecture**.
The AMD64 baseline is the retained actual JC6 scan. ARM64 baseline and both
remediated image sets were scanned during this milestone.

| Image | Stage | Critical | High | Medium | Low | Unknown | Distinct HIGH/CRITICAL IDs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Application | Before | 0 | 54 | 79 | 81 | 15 | 14 |
| Application | After | 0 | 53 | 79 | 81 | 15 | 13 |
| PostgreSQL/pgvector | Before | 4 | 141 | 243 | 204 | 34 | 66 |
| PostgreSQL/pgvector | After | 2 | 104 | 177 | 166 | 33 | 32 |

- Combined distinct HIGH/CRITICAL IDs across both images: **71 -> 40**.
- HIGH/CRITICAL package occurrences: **199 -> 159** per architecture.
- Previously fixable HIGH/CRITICAL occurrences: **33 -> 0**; these represented
  28 distinct advisory IDs, not 33 unique CVEs.
- Distinct advisory IDs across all severities: application **102 -> 101**;
  PostgreSQL **265 -> 181**. Do not add per-image distinct counts as a deduplicated total.
- Both final scan commands returned **exit 1**, correctly enforcing the gate.

Every remaining HIGH/CRITICAL ID appears in
[`JTP_JC_6A_ADVISORIES.md`](../docs/security/JTP_JC_6A_ADVISORIES.md).
The [JSON inventory](../docs/security/JTP_JC_6A_INVENTORY.json) includes packages,
installed versions, architecture coverage, source-package/vendor status, primary
vendor URLs, image identities and family-specific exposure assessments. All
assessments are Codex-authored and require independent review.

## 3. Image/package decisions and remaining risks

| Package/component | Previous | Remediated |
| --- | --- | --- |
| Application libzstd1 | 1.5.7+dfsg-1 | 1.5.7+dfsg-1+deb13u1 |
| DB libzstd1, zstd | 1.5.4+dfsg2-5 | 1.5.4+dfsg2-5+deb12u1 |
| DB libpam0g, libpam-modules, libpam-modules-bin, libpam-runtime | 1.5.2-6+deb12u2 | 1.5.2-6+deb12u3 |
| DB gosu with Go 1.24.6 | Installed, unused non-root startup helper | Removed |
| DB libsqlite3-0 and GPG tooling | SQLite 3.40.1-2+deb12u2 and build-time tooling | Purged with unused dependencies |
| PostgreSQL / pgvector | 16.16 / 0.8.7 | Unchanged |
| Python / application packages | 3.14.10 / accepted lock | Unchanged |

Maintained Python and PG16 Bookworm tags still resolved to the existing pinned
bases. A maintained PG16 Trixie image was inspected, but changes libc/ICU and still
contains the libxml2 issue. Retaining Bookworm avoids an unnecessary collation
change. Simulated systemd removal would uninstall PostgreSQL and was rejected.
No required PostgreSQL-linked library was removed or replaced with unstable
distribution packages.

The two remaining critical findings are:

- **CVE-2026-6653, libxml2:** required PostgreSQL library; Debian postpones the
  supported Bookworm fix and also reports Trixie affected. Parameterized SQL,
  SCRAM, least privilege and a private DB reduce exposure, but do not fix the
  library or prove every XML path unreachable. No exception proposed for approval.
- **CVE-2023-45853, zlib:** Debian says the affected MiniZip code is not built into
  Bookworm zlib binaries; installed-package inspection found no MiniZip package.
  A narrowly scoped non-applicability review is proposed, **not approved**.
  Owner: project owner/security reviewer, acceptance pending. Review expiry:
  **5 December 2026**. No scanner ignore rule was installed.

All remaining HIGH/CRITICAL entries have no supported fixed package version
listed for the retained distributions. Their practical exposure, required runtime
dependencies and compensating controls are documented individually/by package
family in the inventory. They remain unaccepted. See
[vendor evidence and detailed decisions](../docs/CI_SECURITY_FINDINGS.md).

Base digests and patched package versions are explicit. A missing pinned package
fails the build; future byte-identical rebuilds are not claimed because APT
repositories are not snapshot-pinned. Tested image identities are:

| Platform | Application image ID | PostgreSQL image ID |
| --- | --- | --- |
| Linux AMD64 | `sha256:67034414b0b0eb11a9f8989b6c5df8ba2e45b96c427c8568dec98e03ae758d14` | `sha256:4a335de7b5962e8790c59b22fc0f355d0219d326d6a28cac2ed89a2de8ba5b33` |
| Linux ARM64 | `sha256:1fa7fd7edd2296ef17c4b8ce0c27e85299c4b5695b855ffa93100c884281cd1f` | `sha256:3e7f3971d3292e2f47ed7c93f419bda2e5818f331d7d9a1d33a690a97cddd50c` |

These are local Docker image identities, not claims of registry publication.

## 4. Actual regression, integration and recovery evidence

| Run | Passed | Failed/errors | Skipped | Warnings | Exact terminal summary |
| --- | ---: | ---: | ---: | ---: | --- |
| Linux ARM64, native Docker | 310 | 0 | 0 | 1 | `310 passed, 1 warning in 4.47s` |
| Linux AMD64, Docker Desktop emulation | 310 | 0 | 0 | 1 | `310 passed, 1 warning in 23.18s` |

Both include **43 real PostgreSQL integration tests**, of which **38 verify role
permissions**. Bootstrap, migration/writer/reader operations, forbidden grants,
vector persistence/queries, readiness and error handling pass. The warning is the
existing Starlette/httpx TestClient deprecation. Native GitHub-hosted AMD64 is not
verified. Full operational recovery was rehearsed on ARM64, not AMD64.

Actual principal commands:

```bash
python3 ci/run_integration.py --platform linux/arm64
python3 ci/run_integration.py --platform linux/amd64
python3 ci/scan_images.py --platform linux/arm64
python3 ci/scan_images.py --platform linux/amd64
python3 scripts/rehearse_container_recovery.py \
  --seed data/security-jc6a/seed --platform linux/arm64
.venv/bin/ruff check .
python3 ci/check_compose.py
python3 ci/check_publication.py
data/ci/tools/actionlint -shellcheck=""
git diff --check
data/ci/tools/gitleaks git . --log-opts=HEAD --redact=100 \
  --report-format=json --report-path=data/security-jc6a/gitleaks-history.json
```

Application/test/database image builds passed for both platforms. Native ONNX
Runtime/FastEmbed/psycopg imports passed. CI uses synthetic fixtures only, a tmpfs
test database, ephemeral credentials, no provider keys and no external network.
No model weights or real listings are fetched by CI.

The **separate local recovery drill**, using copied genuine cache/model files:

- Restored a legacy-image database into a fresh patched-image database. **23 jobs
  and 23 vectors** matched exact hashes, together with three role records, four
  table owners, 40 effective table-grant rows and collation metadata.
- Repeated bootstrap succeeded. Recreating the patched database container on its
  disposable persistent volume preserved the same data/permission fingerprints.
- All five services started; DB/API/worker/frontend became healthy, bootstrap
  exited 0. DB ran as 999:999; other services as 10001:10001. Only the frontend
  had a host binding, on loopback; database/backend had none.
- Actual `password_encryption` and every inspected HBA authentication method were
  `scram-sha-256`; login-role verifiers were confirmed SCRAM using a boolean-only
  query. No password or verifier was printed.
- `/health`, `/ready`, `/ready?capability=semantic`, `/jobs?limit=3`,
  `/recommendations?q=python&limit=3`, `/search?q=python&limit=3` returned **200**
  before and after the controlled outage. At those probes: 20 serveable jobs,
  one lexical Python match and 20 hybrid candidates. These are response counts,
  not new retrieval-quality metrics. Hybrid search used the real cached local model.
- Stopped DB: lexical and semantic readiness returned **503**; worker reported
  database persistence failure. After restart, persistence and readiness recovered.
- A deliberate worker SIGKILL led to **restart count 1** and a healthy worker;
  a second writer was denied with `WriterBusy`.
- Frontend health and frontend-to-backend HTTP both returned **200**. No browser
  screenshot/layout acceptance was repeated; frontend code is unchanged.
- Rehearsal source network access was blocked. Initial, failed, recovered and
  final worker reports each showed **zero HTTP request attempts**. Original cache
  timestamps were preserved; no fabricated jobs or freshness timestamps were used.

The rehearsal returned `status: passed` and cleaned only its new random projects
and volumes. The original working database, model/data volumes and healthy demo
were preserved. A private disposable dump remains ignored with mode 0600.

## 5. Files, functions, defects and tradeoffs

Created `Dockerfile.postgres`, `scripts/rehearse_container_recovery.py`,
`docs/security/JTP_JC_6A_ADVISORIES.md`, `docs/security/JTP_JC_6A_INVENTORY.json`,
`docs/security/PUBLIC_HISTORY.md` and this handoff.

Modified `Dockerfile`, `.dockerignore`, `compose.yaml`, `ci/compose.yaml`,
`ci/run_integration.py`, `ci/scan_images.py`, `scripts/container_database_tests.py`,
`README.md`, `IMPLEMENTATION_PLAN.md`, `docs/CI.md`, `docs/CI_SECURITY_FINDINGS.md`
and `docs/CONTAINERS.md`.

Important functions: integration/scanner `main()` now handle the derived DB and
its identity; recovery `main()` creates isolated resources and orchestrates restore,
capability probes and cleanup. The recovery fingerprint compares ordered records,
vectors, ownership, canonical effective grants and collation, not incidental ACL
array serialization. No new application API or database schema object was added.

Verification defects encountered and corrected:

1. Initial restore comparison was too strict about ACL array representation;
   canonical effective-grant comparison passes with data/roles/collation unchanged.
2. Initial recovery probes supplied an unsupported `mode` query parameter and
   correctly got 422. Correct existing `/search?q=...` requests now pass; no API
   change was made to accommodate the faulty probe.
3. The deliberate SIGKILL returned 137, which the initial harness treated as
   unexpected. The harness now accepts only 0/137 for that action and independently
   verifies the restart and health. Earlier incomplete attempts are retained privately.
4. CI removes its one-off test container after writing bind-mounted XML, avoiding
   the previous redundant stop diagnostic. Final CI cleanup completed successfully.

Remaining limitations: strict image gate fails; vendor-supported fixes are absent
for residual findings; no risk accepted; no hosted run; AMD64 is locally emulated;
full operational recovery is ARM64-only; future APT availability can affect rebuilds.
Dependency auditing was not repeated because the lockfile is unchanged; JC6's
86-package clean audit is historical evidence, not a fresh JC6A scan.

## 6. Publication and security audit

- Branch: `codex/jtp-jc-6-publication`.
- Implementation commit: `b4fea0739c28b9f130d40427de455404f1b3ae2d`.
- Public-main base preserved: `4cac28ed9b56bb2c65fd2bb93a9550155307926b`.
- Original private checkpoint preserved separately:
  `2af8159039b8efb9b2b62de08d2abe0f1000fa30`; it is not a candidate ancestor.
- Original working tree is clean. Candidate implementation checkpoint is clean;
  this report is saved in a subsequent local documentation checkpoint.
- Staged Gitleaks passed; implementation history scan examined **16 reachable
  commits** and reported `no leaks found`. Final documentation must also pass the
  same redacted scan before delivery.
- In-memory comparison of **11 genuine local secret values** against candidate
  files found zero matching files. Values were never logged. `.env.example`
  remains safe; actual secrets, databases, caches, models and raw logs are ignored.
- Current-tree privacy, Compose policy, Ruff, actionlint and whitespace checks pass.
  Docker build inputs remain allowlisted; no secret was passed as a build argument.

Eight already-public Markdown files contain historical workstation paths. Their
locations are documented separately in [PUBLIC_HISTORY.md](../docs/security/PUBLIC_HISTORY.md),
without repeating the path values. The current tree is sanitized; preserving
public history means those older versions remain. No history rewrite or private
commit import was performed. No hosted workflow or remote write was triggered.

## 7. Rollback, authorship and learning

The working demo still uses its accepted JC4B images/volumes. For candidate
rollback, stop only the candidate project, preserve its volumes/secrets, and use
the prior known image/config from a separate checkout. The patch keeps PG16,
Bookworm libc/ICU and schema unchanged. Keep a private backup and verify restored
hashes/permissions before any future data cutover; never apply `down --volumes`
to the working application. The rehearsal's deletion is restricted to its own new
randomly named projects.

All milestone implementation, investigation, tests/harness and documentation were
Codex-generated under user direction. No independently user-written code was added.
Interview concepts: source-package versus binary applicability; vulnerability
severity versus exposure; supported security backports; immutable image identity;
non-root OS users versus database roles; SCRAM; logical backup versus persistent
volumes; canonical authorization checks; liveness/readiness; emulation versus native
execution; residual-risk ownership and time-bounded exceptions.

## 8. Exact next steps after authorization

Recommended next single milestone: **JTP-JC-6B — Independent Residual-Risk Review
and Publication/Hosted-CI Verification**. First review the 40 residual IDs and the
narrow MiniZip non-applicability proposal. Await supported fixes or explicitly
reviewed, advisory-specific decisions; do not silently weaken the current gate.
No such decision was made here.

After explicit publication authorization, verify clean status and remote ancestry,
then push only this candidate branch as an ordinary branch. Commands below are
instructions for future authorized execution; they were **not executed**:

```bash
git status --short
git rev-parse HEAD
git ls-remote origin refs/heads/main refs/heads/codex/jtp-jc-6-publication
git push -u origin codex/jtp-jc-6-publication
gh run list --branch codex/jtp-jc-6-publication --commit "$(git rev-parse HEAD)"
gh run watch RUN_ID --exit-status
gh run view RUN_ID --json conclusion,headSha,jobs,url
```

Stop on an unrelated remote branch/history conflict; never force-push, push all
refs/tags or publish private JTP branches. Confirm both workflows ran on the exact
candidate SHA, inspect failures and allowed artifacts, and record actual run URLs.
With the current unchanged policy, image scanning is expected to fail until the
residual findings are resolved or explicitly reviewed through a future change.
Do not claim hosted CI verified or merge/deploy automatically.

## Evidence Needed for Verification

- Independent review of the implementation and final documentation checkpoints,
  clean Git status, public-base ancestry and absence of private JTP ancestors.
- Inspect all 40 residual IDs, package/version evidence and primary vendor links;
  review the pending MiniZip proposal by its stated expiry. Scanner counts alone
  cannot approve security or prove exploitability.
- Private local evidence: `data/security-jc6a/` contains baseline/final scan logs,
  package and SCRAM evidence, recovery JSON/logs, failed-attempt records, private
  disposable dump and redacted audits. `data/ci/reports/` contains full scan JSON,
  image IDs, JUnit and build logs. These files are ignored; review private paths
  and data before sharing any raw artifact.
- Reproduce tests/scans for the exact images and reassess advisories before release.
  Independently exercise native AMD64 if required beyond local emulation.
- Explicit authorization followed by actual hosted Actions run URLs, exact SHAs,
  results and artifacts. No hosted run or remote publication exists for JC6A yet.
