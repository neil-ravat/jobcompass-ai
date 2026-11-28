# CI security findings — 28 November 2026

**The container-advisory gate is failing.** The candidate's tests and configuration
checks pass, but that does not establish release security. No findings are ignored
or downgraded by the workflow. Hosted CI remains unverified.

Scanners: pip-audit 2.10.1, Trivy 0.76.2 and Gitleaks 8.30.1. Scans used live
advisory data during this milestone. Reports can change as advisory databases do.
Full local JSON is in ignored `data/ci/reports`; hosted jobs will upload only the
explicitly allowed test/redacted security artifacts after an authorized run.

## Dependency and secret checks

The locked Python dependency audit found no known vulnerabilities in 86 packages,
including the QA group. This covers the exported dependency graph and PyPI's
advisory service; it does not cover all OS packages or packages vendored inside
build tools. Gitleaks scans the candidate's reachable history with full redaction.
The candidate tree is also checked for private files, workstation paths and contact
metadata. No real provider keys are required or provided to CI.

## Final runtime image scan (Linux AMD64)

Counts below are package/advisory occurrences, **not unique CVEs**.

| Image | Critical | High | Medium | Low | Unknown | Unique advisory IDs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Application | 0 | 54 | 79 | 81 | 15 | 102 |
| PostgreSQL/pgvector | 4 | 141 | 243 | 204 | 34 | 265 |

For application HIGH/CRITICAL findings, one occurrence lists a fix and 53 have
no fixed version listed. For PostgreSQL, 32 list fixes and 113 do not. An absent
fixed version is a scanner/vendor state, not evidence that a finding is harmless.
The scanner returned exit 1 through the policy wrapper as intended.

The application image derives from pinned Python 3.14.10 / Debian 13.8. Its
remaining results are OS packages. The immediately actionable reported fix is
`libzstd1`: CVE-2026-124851, installed `1.5.7+dfsg-1`, fixed
`1.5.7+dfsg-1+deb13u1`. A reviewed base-image refresh or explicitly pinned package
rebuild, followed by full regression/scan repetition, is still required.

The pinned PostgreSQL 16.16 / pgvector 0.8.7 image derives from Debian 12.15. Its
four CRITICAL occurrences are:

| Advisory | Component | Scanner fixed-version evidence |
| --- | --- | --- |
| CVE-2025-7458 | libsqlite3-0 | No fixed version listed for this image's package |
| CVE-2026-6653 | libxml2 | No fixed version listed for this image's package |
| CVE-2023-45853 | zlib1g | No fixed version listed for this image's package |
| CVE-2025-68121 | Go standard library in gosu | 1.24.13 / 1.25.7 or later listed |

Vendor context must accompany severity review. Debian describes the SQLite issue
as requiring crafted SQL execution and records a minor/no-DSA decision for
Bookworm ([tracker](https://security-tracker.debian.org/tracker/CVE-2025-7458)).
Debian records the libxml2 fix as postponed for Bookworm
([tracker](https://security-tracker.debian.org/tracker/CVE-2026-6653)). The zlib
advisory concerns MiniZip; package applicability needs review rather than an
assumption that every zlib use is exploitable
([tracker](https://security-tracker.debian.org/tracker/CVE-2023-45853)). The Go
advisory concerns TLS session resumption
([Go advisory](https://pkg.go.dev/vuln/GO-2026-4337)); its presence in a utility
binary is not proof that the affected call path is used by this application.
None of these observations suppresses the gate.

## Remediation performed and still required

Performed: updated pinned uv build tooling to 0.13.10 and removed uv, its build
cache and unused global pip from the application image. The initial scan's
application CRITICAL finding was in the build tool's ZIP dependency. Additional
HIGH Python findings were vendored inside global pip, not the application venv;
filesystem inspection confirmed the runtime already used urllib3 2.8.0. Final
scanning reports no application CRITICAL or Python-package findings. No application dependency version
or recommendation algorithm was changed to obtain that result.

Remaining, in priority order:

1. Review the PostgreSQL image's four CRITICAL findings and available package/gosu
   fixes with upstream/vendor evidence. Prepare a tested compatible base-image
   update or carefully scoped derived image; do not change the working database
   merely to silence a scanner. The current upstream `pg16` tag resolved to the
   same pinned digest during inspection.
2. Apply/review available OS fixes, including the application libzstd1 update,
   then repeat both-architecture builds, role tests and image scans.
3. Triage unfixed findings for applicability and vendor status. Any proposed
   exception needs an explicit advisory/package scope, justification, owner and
   review expiry. No blanket waivers are prepared here.
4. Review MEDIUM/LOW/UNKNOWN inventory as part of that work. The automatic failure
   threshold is HIGH/CRITICAL, not an assertion that lower findings are safe.

This milestone adds honest automated gates and a sanitized source candidate.
It does not claim that all security findings are remediated, that scanner coverage
is complete, or that the current images are ready for public deployment. A new
security-remediation milestone and explicit publication authorization are still
needed before treating the overall delivery pipeline as verified.
