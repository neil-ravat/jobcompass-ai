# JobCompass — OPENSSL1 Targeted OpenSSL Security Patch

Date: 5 December 2026 (Asia/Kolkata).

**Targeted patch verified locally on both architectures. The overall strict
security gate remains FAIL. No push, hosted CI, deployment or exception occurred.**

## Authorization, requirements and implementation

The user authorized the proposed bounded OpenSSL patch after publication acceptance.
Base: `44d416556807f56059ba25a0a19e0a1431f3dd96`.
Local branch: `codex/openssl-security-patch`. Final checkpoint is recorded in the
review evidence's `FINAL_COMMIT.txt` and manifest after this report is committed.
The accepted publication branch and earlier private checkpoints are preserved.

The only runtime change is in `Dockerfile`: pin `libssl3t64`, `openssl` and
`openssl-provider-legacy` from `3.5.9-1~deb13u1` to **`3.5.10-1~deb13u1`**.
The existing Python base digest and libzstd pin are unchanged. No distribution,
Python dependency, application, test, retrieval, schema, role, PostgreSQL Dockerfile,
Compose, workflow or security-policy change was made. No functions/classes/API
endpoints were added or changed.

Tracked files changed: `Dockerfile`, `IMPLEMENTATION_PLAN.md`, and this report.
Private verification tooling and evidence are in ignored `data/security-openssl1/`.
The scope does not include shadow, libxml2, MiniZip or other package remediation.

## Signed-package and runtime verification

The accepted Bookworm database image's Debian archive keyring verified the official
Trixie security InRelease using gpgv (exit 0). The signed metadata was dated
4 December 2026, 18:24:09 UTC and valid until 11 December, 18:24:09 UTC.
The SHA256 trust chain covered both architecture package indexes and all six
exact package downloads. Signature fingerprints, keyring hash and package hashes
are preserved in the evidence.

Complete package inventories show **only those three packages changed**, with no
added or removed packages, on both ARM64 and AMD64. Python dependency inventories
and all packaged application/frontend/migration/config/lock files match the base.
PostgreSQL package inventories and filesystem-layer digests are unchanged.

Installed `openssl`, `libssl.so.3`, `libcrypto.so.3` and `legacy.so` bytes matched
the corresponding signed Debian packages on each architecture. Python and the CLI
both report OpenSSL 3.5.10. A separate certificate-verified HTTPS loopback request
passed over TLS 1.3 on each architecture, under the non-root user with external
networking disabled. Generated test certificates/keys existed only in disposable
container tmpfs and were not retained or logged.

Primary vendor evidence:
[CVE-2026-107494](https://security-tracker.debian.org/tracker/CVE-2026-107494) and
[CVE-2026-124709](https://security-tracker.debian.org/tracker/CVE-2026-124709).

## Actual new regression results

```text
$ python3 ci/run_integration.py --platform linux/arm64
351 passed, 1 warning in 4.31s

$ python3 ci/run_integration.py --platform linux/amd64
351 passed, 1 warning in 23.64s
```

Each run exited 0 with **351 passed, zero failures/errors/skips, one existing
Starlette/httpx warning**, including **46 PostgreSQL/pgvector tests and 38 permission
tests**. ARM64 was native; AMD64 was emulated on ARM64. Counts are actual new
executions, not the prior hosted results. SQL/roles/vector operations were real;
provider/model calls were mocked or blocked. No model download occurred in tests.
The existing harness created dedicated disposable `_test` databases and ephemeral
credentials on private networks, then removed only its own test resources.

Compose security policy and `git diff --check` passed. The 351-test suite itself
was not altered. Backup/restore was not repeated because PostgreSQL's image layers,
packages and schema are unchanged; accepted JC6D recovery evidence remains
historical and preserved.

## Exact final images

| Image | Platform | Local immutable image ID |
| --- | --- | --- |
| application | linux/arm64 | `sha256:95af15be708fb8c4aeeb814ac464bf242a0e574e8071481b6e7d083b8aaf7a6f` |
| postgresql | linux/arm64 | `sha256:af77784c8a22db9d4ae6123b4a45173b0882e8f85124d62b02296495d411057f` |
| application | linux/amd64 | `sha256:f2d2d102a61866d6766368ff821f2bb1e54a873ff1cf9413e0e389a6df3521c7` |
| postgresql | linux/amd64 | `sha256:cdaace581d954b4a2389ca759e10a2f387a656a6b109ec5104a54e05a2f1867a` |

All identities match the regression images and final scan metadata. Dedicated
local tags retain the before/after images; no container image was published.

## Controlled before-and-after scans and gate

Trivy 0.76.2 scanned both retained pre-patch application images and all four final
application/database images. All six scanner executions returned 0 (completed).
Every scan used the same frozen current vulnerability database:

- Updated: `2026-12-04T13:10:37.247877461Z`.
- Downloaded: `2026-12-04T19:52:14.142587Z`.
- SHA256: `d576cbcaf338f478512f8c554b8eb9260000a1d6ea3c73664993f72dbd1ca7a2`.

Both architectures produced identical finding inventories. Counts below are
package-advisory occurrences **per architecture**:

| Image / phase | Critical | High | Medium | Low | Unknown |
| --- | ---: | ---: | ---: | ---: | ---: |
| Application before | 0 | 53 | 80 | 89 | 12 |
| Application after | 0 | 47 | 62 | 74 | 12 |
| PostgreSQL after, unchanged packages | 2 | 85 | 192 | 177 | 21 |

Both targeted advisory IDs are absent from the final application scans. The package
update removed **six HIGH occurrences per architecture** and also removed 18 MEDIUM
and 15 LOW occurrences. No new application advisory occurrence was introduced.
Combined distinct HIGH/CRITICAL IDs: **38 → 36**. Combined H/C occurrences:
**140 → 134 per architecture**, or **280 → 268 across both**.

The unchanged any-HIGH/CRITICAL policy was evaluated against the exact final scan
JSON. Actual gate commands:

```text
python3 data/security-openssl1/security_gate.py --platform linux/arm64
Security gate: FAIL
Exit code: 1

python3 data/security-openssl1/security_gate.py --platform linux/amd64
Security gate: FAIL
Exit code: 1
```

The application still has 47 HIGH occurrences; PostgreSQL has 85 HIGH and two
CRITICAL occurrences. All 36 distinct residual IDs and package versions are
included. No remaining H/C occurrence has a listed fixed version in this snapshot.
The critical libxml2 and MiniZip findings remain unsuppressed; no non-applicability
exception or residual risk was accepted. Shadow remains documented and unpatched.
Scanner completion and passing application tests do not confer security approval.

## Failures, operational notes and limitations

Docker Desktop initially had no reachable engine; it was started for verification.
A UI inspection attempt timed out. Once the engine became ready it automatically
resumed existing local containers, including the existing JobCompass worker.
Verification did not target their databases or invoke a live source-refresh command;
their ordinary background activity was not audited. No existing database/volume was
deleted, restored, migrated or used as the test target. Original CI image identities
were retained and prior CI reports copied before the harness reused its output paths.

Two auxiliary diagnostic attempts failed because Codex initially interpreted
Python's OpenSSL version tuple as `(3, 5, 10)` instead of its actual representation
`(3, 5, 0, 10, 0)`. CLI output, runtime library linkage and signed binary comparison
confirmed the installed version. The verification helpers were corrected and the
complete runtime/TLS check then passed. Failed-attempt logs are preserved. No image
or application change was needed to correct those verification assertions.

The initial Debian aggregate advisory URL was unavailable through the web reader;
both individual vendor advisories were accessible, and actual signed repository
verification succeeded. No trust bypass was used.

No hosted execution or publication of this patch is claimed. Public main remains
the accepted publication checkpoint; earlier hosted results describe that earlier
commit. Local source/evidence privacy checks and redacted secret scans precede the
new local checkpoint and sanitized bundle. No secrets, private paths, runtime data,
model weights, private Git history, raw package archives or scanner DB are bundled.

## Decisions, recovery and learning

Exact package pins make the supported update reviewable without broad upgrades.
Separate retained baseline images and a fixed scanner DB isolate the package
patch's effect. Existing application behavior and security controls are preserved.
No schema rollback is needed. For a future authorized rollout, retain previous
images and volumes; reverting this Dockerfile pin would reintroduce known OpenSSL
findings and should not be treated as a security fix. No runtime rollout occurred.

All patch, documentation and verification tooling were Codex-generated; no
independently user-written work is claimed. Interview topics: signed repository
trust chains, dynamic library loading, certificate verification, native/emulated
regressions, unique advisories versus package occurrences, and functional tests
versus vulnerability-policy acceptance.

## Next single recommended task

Independent review of this bounded patch and its evidence. No automatic push,
hosted run, broader remediation or risk acceptance follows. Any such next task
requires separate authorization. The overall security gate remains FAIL.

## Evidence Needed for Verification

Check the final checkpoint/diff, signed metadata and package hashes, only-three-
package inventory changes, both 351-case JUnit reports, TLS results and exact image
identities. Recalculate the before/after counts from the six scan JSON files and
reproduce each exit-1 policy result. Compare with the preserved original hosted
and JC6D evidence without presenting historical executions as new results.
