# JobCompass — JTP-JC-6D Targeted PostgreSQL Security Patch

Date: 30 November 2026 (Asia/Kolkata).

**Targeted patch verified on both architectures. Overall release-security gate
remains FAIL. No publication, hosted CI, deployment or risk acceptance occurred.**

## Scope and implemented change

Base implementation: `90d5b1811f9b1725044062e81d6ea626636f846c`.
The final local checkpoint is recorded in the evidence bundle's
`FINAL_COMMIT.txt` and `VERIFICATION_MANIFEST.json` after this report is committed.

The only runtime change is one exact package pin in `Dockerfile.postgres`:
`zlib1g=1:1.2.13.dfsg-1+deb12u1`, replacing installed `1:1.2.13.dfsg-1`.
Full installed-package comparisons show **only zlib1g changed** in each database
image, with no added or removed packages. PostgreSQL remains 16.16, pgvector 0.8.7.
Application filesystem layers and packages are identical to JC6C. No application
functions, API endpoints, retrieval logic, frontend, schema, migration, roles,
dependency lock, Compose controls or vulnerability policy changed.

Tracked files changed: `Dockerfile.postgres`, `IMPLEMENTATION_PLAN.md`,
`docs/security/JTP_JC_6D_SHADOW_NOTE.md`, and this handoff. Verification scripts and
evidence live under ignored `data/security-jc6d`; private seeds/dumps/secrets are
excluded from the deliverable. No synthetic application listings were introduced.

## Signed package and installed-byte verification

The accepted Bookworm image's Debian archive keyring and gpgv 2.2.40 verified the
official security InRelease signature (exit 0). Metadata was dated 30 November
2026, valid until 7 December, and identified `bookworm-security`. The verified
chain was **keyring → signed InRelease → SHA256 of each architecture's Packages.xz
→ package version/architecture and .deb SHA256**. Both architecture downloads
matched their signed indexes. The installed library bytes in each patched image
also matched the verified .deb after extraction into disposable tmpfs.

The update addresses [CVE-2026-85091](https://security-tracker.debian.org/tracker/CVE-2026-85091)
and [CVE-2026-27171](https://security-tracker.debian.org/tracker/CVE-2026-27171),
as confirmed by [Debian DLA-4951-1](https://security-tracker.debian.org/tracker/DLA-4951-1).
Fingerprints, signed metadata, URLs, validity times, hashes, exit codes and
installed-library evidence are included. No trust checks were disabled.

## Actual new tests and recovery

```text
$ python3 ci/run_integration.py --platform linux/arm64
351 passed, 1 warning in 4.30s

$ python3 ci/run_integration.py --platform linux/amd64
351 passed, 1 warning in 23.24s
```

Each run: **351 passed, 0 failed, 0 errors, 0 skipped, 1 warning; exit 0**.
Each includes all **46 real PostgreSQL/pgvector integration tests and 38 permission
tests**. The warning is the existing Starlette/httpx deprecation. ARM64 ran natively;
AMD64 ran under local emulation. These are fresh JC6D executions, not reused
counts. Timings are pytest durations, not full build times. Provider/model/LLM
requests were mocked or blocked; SQL persistence, vector queries and grants were real.

New disposable rehearsals ran via:

```bash
python3 data/security-jc6d/rehearse_database.py --platform linux/arm64
python3 data/security-jc6d/rehearse_database.py --platform linux/amd64
```

Both exited 0. Each restored **23 genuine cached jobs and 23 cached vectors** from
a pre-patch database into a patched one. Record, vector, snapshot metadata, role,
ownership, ACL and collation fingerprints matched before/after restore and after
forced container recreation using its persistent volume. Bootstrap repeated
without changing those fingerprints. The reader queried all 23 vectors; pgvector
0.8.7 and SCRAM were verified. Migration/reader/writer roles had no superuser,
database-creation, role-creation, replication or bypass-RLS privileges. Internal
networking, non-root/read-only execution and no published DB ports were confirmed.

The original cached timestamps were not changed; this was a persistence/recovery
test, not a claim that old listings were current. No source refresh or model
download occurred. Only the four new rehearsal projects/volumes were removed;
all pre-existing volumes were confirmed preserved. Existing application databases
were never targeted. Private dumps and temporary credentials were removed.

One initial recovery attempt and an old-image comparison probe failed because
retagged, untagged CI image IDs no longer resolved locally. No source DB started
in that attempt; its new empty resources were cleaned up. We rebuilt the accepted
pre-patch Dockerfile under separate tags and verified its complete package
inventory matched JC6C before retrying. The final rehearsals passed. Failed
attempt evidence is retained separately; it is not hidden or counted as passing.
Application equivalence was confirmed by identical complete filesystem-layer
digests and fresh source/package checks, without relying on the missing old tag.

## Final images, scans and unchanged gate

| Image | Architecture | Exact final image ID |
| --- | --- | --- |
| Application | ARM64 | `sha256:f5e6eabfb3295fef2c4334dcffd0f87e368fa733826d213afdc52160353309d3` |
| PostgreSQL | ARM64 | `sha256:ef13f1e20b10ca9d1995e4b2ebd9e35411c7bb753af5a7c7a2bd28d310c7404f` |
| Application | AMD64 | `sha256:29805ecf249842f2d0c862c2829e9e0210e4be4e805db49af472d904517fe331` |
| PostgreSQL | AMD64 | `sha256:7168e578e905accf0b8e7919f065021a9a144e8ad0a00d94267a24b37559d579` |

Trivy 0.76.2 scanned these exact images separately on 30 November,
16:48:35–16:48:39 UTC. All four scanner processes returned **0 (completed)**.
The current DB snapshot was checked before scanning, then frozen across all four
scans; it is the same snapshot used in JC6C, enabling a controlled comparison:
updated **30 November 13:07:49 UTC**, next update **1 December 13:07:49 UTC**,
SHA256 `0b0ccf1e6b383f1714e95a0d707fe6629acc17ede1e5fd7900cfdf65f9823395`.
All severities/unfixed findings were retained. No ignore, VEX or exception applied.

Counts below are **per architecture**; ARM64 and AMD64 were independently scanned
and have identical finding inventories:

| Image / stage | Critical | High | Medium | Low | Unknown |
| --- | ---: | ---: | ---: | ---: | ---: |
| Application, JC6C → JC6D | 0 → 0 | 53 → 53 | 79 → 79 | 81 → 81 | 15 → 15 |
| PostgreSQL, JC6C → JC6D | 2 → 2 | 104 → 103 | 180 → 179 | 166 → 166 | 30 → 30 |

Both targeted advisory IDs are absent from the new scans. No advisory ID was
introduced. Combined distinct HIGH/CRITICAL IDs: **40 → 39**. H/C package-advisory
occurrences: **159 → 158 per architecture**, or **318 → 316** across both.
The complete 39-ID residual inventory and exact package versions are included.

The unchanged any-HIGH/CRITICAL gate returned **exit 1 / FAIL on each architecture**.
Scan success is not security approval. The libxml2 critical remains unsuppressed;
the MiniZip critical still appears on updated zlib1g and its non-applicability
proposal remains unapproved. No remaining H/C occurrence has a listed fixed
version in this snapshot. The existing UNKNOWN-severity shadow update is recorded
separately in `docs/security/JTP_JC_6D_SHADOW_NOTE.md`; it was not applied.

## Decisions, privacy, limitations and recovery

An exact supported Bookworm package pin preserves the database major version and
existing dependencies while failing the build if that version is unavailable.
This is a single-package patch, not a distribution upgrade. Signed metadata proves
package provenance, not absence of unrelated vulnerabilities. The strict gate
continues to report all residual findings. Future repository or vulnerability-DB
updates can change results; exact image IDs and evidence hashes bound these claims.

New verification also includes Compose policy, lint, whitespace, source-diff and
privacy checks. The evidence bundle includes actual terminal/JUnit output,
signature/version evidence, source diff, image/scan manifests, recovery evidence
and residual inventory. Privacy transformations are logged, and scan identity,
severity, installed/fixed versions and counts are verified unchanged. No real
credentials, workstation paths, private Git history, runtime databases, cached job
contents, model weights or private logs are included. Existing historical public
paths were not rewritten. Hosted CI, deployment and live-provider behavior remain
unverified and outside this milestone.

No migration rollback is needed. The working application was not upgraded by
this verification. Keep its original volumes and secrets intact. If a later
authorized rollout needs rollback, retain the previous known image and restore
only into a separately chosen disposable target first; reverting zlib restores
the two known findings. Never delete existing volumes or rotate credentials as
part of this package rollback.

All patch, test orchestration and documentation work was generated/executed by
Codex; no independently user-written implementation is claimed. Concepts for
later study: signed repository trust chains, exact version pins, native/emulated
tests, least privilege, logical backups versus volume persistence, and scan
completion versus vulnerability-policy acceptance.

## Next single recommended task

Independent manager review of JC6D and this evidence. The targeted patch meets
its measured acceptance checks, but release-security approval remains withheld.
No next feature, package-remediation, publication or hosted-CI milestone is started.

## Evidence Needed for Verification

Verify the final commit/source diff, signed metadata chain, installed-library
hashes, both 351-case JUnit reports and recovery fingerprints. Confirm the two
targeted IDs are absent and the 39 residual IDs still fail the unchanged gate.
Any publication, hosted CI, deployment or advisory-specific acceptance remains a
separate manager decision. Future exact rescans require the recorded DB snapshot;
the large scanner DB and package-index binaries remain local, with hashes/URLs
recorded for reproduction instead of enlarging the sanitized evidence bundle.
