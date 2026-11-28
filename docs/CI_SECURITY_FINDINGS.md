# Container security assessment — JTP-JC-6A

**Release gate: FAIL. Functional verification passes; unresolved HIGH/CRITICAL
findings prevent security approval. No exception is installed or approved.**
Hosted CI has not run and no source branch/image was pushed or deployed.

## Independent architecture results

Trivy 0.76.2 produced matching counts in separate Linux AMD64 and ARM64 scans.
Counts are package/advisory occurrences **per architecture**, not unique CVEs.
The AMD64 before results retain the actual JC6 scan; ARM64 baseline and both
patched image sets were scanned during JC6A. Full raw JSON remains private under
`data/security-jc6a/before` and `data/ci/reports`.

| Image | Stage | Critical | High | Medium | Low | Unknown | Distinct HIGH/CRITICAL IDs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Application | Before | 0 | 54 | 79 | 81 | 15 | 14 |
| Application | After | 0 | 53 | 79 | 81 | 15 | 13 |
| PostgreSQL | Before | 4 | 141 | 243 | 204 | 34 | 66 |
| PostgreSQL | After | 2 | 104 | 177 | 166 | 33 | 32 |

All **33 previously fixable HIGH/CRITICAL occurrences** per architecture are
absent after remediation. No remaining HIGH/CRITICAL occurrence has a supported
fixed version listed for the retained distribution packages. There are **40
distinct remaining HIGH/CRITICAL advisory IDs across both images** (some IDs
appear in both). Scanner/vendor status is time-dependent and not a safety proof.

Every remaining ID is listed in the [deduplicated advisory table](security/JTP_JC_6A_ADVISORIES.md).
The [machine-readable inventory](security/JTP_JC_6A_INVENTORY.json) records installed
versions, affected packages/architectures, image identities, Debian release status,
primary vendor links and practical exposure assessments. Those assessments are
Codex-authored and require independent review.

## Remediated packages and runtime requirements

| Component | Before | After / decision |
| --- | --- | --- |
| Application libzstd1 | 1.5.7+dfsg-1 | 1.5.7+dfsg-1+deb13u1 |
| DB libzstd1 and zstd | 1.5.4+dfsg2-5 | 1.5.4+dfsg2-5+deb12u1 |
| DB libpam0g, libpam-modules, libpam-modules-bin, libpam-runtime | 1.5.2-6+deb12u2 | 1.5.2-6+deb12u3 |
| DB gosu / bundled Go runtime | Go 1.24.6 bundled in gosu | Removed; the stack already starts PostgreSQL as UID 999 |
| DB SQLite/GPG tooling | SQLite 3.40.1-2+deb12u2 plus GPG tools | Purged with unused dependencies; PostgreSQL does not link SQLite |
| PostgreSQL / pgvector | 16.16 / 0.8.7 | Unchanged |
| Python / application lockfile | 3.14.10 / accepted lock | Unchanged |

The PAM and Zstandard changes are supported Debian security updates:
[PAM evidence](https://security-tracker.debian.org/tracker/CVE-2025-6020),
[Zstandard evidence](https://security-tracker.debian.org/tracker/CVE-2026-124851).
Package versions are explicit and base images remain digest-pinned. If a pinned
package is unavailable, builds fail rather than silently choosing a different one.
The package repository is not snapshot-pinned, so identical bytes across future
rebuilds are not claimed; recorded image IDs identify the tested outputs.

The PostgreSQL entrypoint calls gosu only when starting as root. The derived image
sets `USER 999:999`; root startup is deliberately unsupported. SQL administration
still uses the separate admin credential through the non-root bootstrap service.
GPG tools were needed to construct upstream packages, not to run the database;
APT's signature-verification dependencies remain. No required PostgreSQL library
was removed. Simulated systemd removal would uninstall PostgreSQL and was rejected.

## Base-image evaluation and remaining critical findings

Maintained Python 3.14.10 slim and pgvector 0.8.7/PG16 Bookworm tags resolve to the
existing pinned base digests. The maintained PG16 Trixie alternative was inspected
at `sha256:c28c0b700f3f1b5eec14082b31ad6e7c8a566d14386323609c615315e7c0ffc8`.
It retains PostgreSQL 16.16 but changes libc/ICU and still carries the libxml2
vulnerability. Bookworm was retained to avoid an unnecessary collation migration.
No unsupported unstable-distribution library was mixed into the database image.

- **CVE-2026-6653 / libxml2 2.9.14+dfsg-1.3~deb12u6:** PostgreSQL links the library.
  Debian postpones the Bookworm fix and also lists Trixie as affected
  ([vendor evidence](https://security-tracker.debian.org/tracker/CVE-2026-6653)).
  Parameterized application SQL, SCRAM, constrained roles and private networking
  reduce exposure; they do not fix the library. No arbitrary XML/SQL evaluation
  endpoint is exposed, but non-reachability is not proven. Gate remains blocked.
- **CVE-2023-45853 / zlib1g 1:1.2.13.dfsg-1:** Debian states that the vulnerable
  contrib/MiniZip code is not built into Bookworm's binary packages
  ([vendor evidence](https://security-tracker.debian.org/tracker/CVE-2023-45853)).
  Both patched images were inspected; the DB has no installed MiniZip package.
  A narrow non-applicability review is proposed only. Owner: project owner/security
  reviewer, acceptance pending. Review expiry: **5 December 2026**. No ignore rule
  or approval was applied; the scanner still fails this finding.

SQLite's critical finding and the Go critical finding were eliminated by removing
unused runtime components. Remaining HIGH findings concern required OS/transitive
packages. Their family-specific exposure and vendor status are recorded for all
40 IDs in the inventory, including XML, compression, terminal tooling, Kerberos,
LDAP, local privilege paths, Python SQLite and OpenSSL QUIC. Package presence does
not by itself demonstrate that an affected call path is reachable.

## Verification and release decision

Both architectures passed 310 tests, including 43 real PostgreSQL tests (38 role
permission tests). ARM64 ran natively; AMD64 ran under local Docker Desktop
emulation. Native hosted AMD64 is unverified. A separate ARM64 five-service drill
verified real cached lexical/hybrid retrieval, restore and recreation hashes,
SCRAM, readiness failure/recovery, worker restart and single-writer exclusion.
The original application database and volumes were untouched.

The HIGH/CRITICAL gate is unchanged: unfixed findings also fail. No blanket waiver,
`continue-on-error`, severity downgrade or scanner exclusion was added. Await
supported fixes or independent advisory-specific decisions before calling release
security approved. Publication requires explicit authorization; hosted CI needs an
actual run on the exact candidate commit. See the [handoff](../reports/JTP_JC_6A_HANDOFF.md)
and [separate public-history privacy record](security/PUBLIC_HISTORY.md).
