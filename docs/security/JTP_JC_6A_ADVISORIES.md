# Remaining HIGH/CRITICAL advisory inventory — JTP-JC-6A

**Gate: FAIL. No residual risk accepted and no scanner exceptions installed.**

The table deduplicates advisory IDs across both images. Each occurrence count is
per architecture; the separately executed AMD64 and ARM64 scans match. Full
installed versions, affected packages, Debian release status, image identities and
practical exposure assessments are in [the JSON inventory](JTP_JC_6A_INVENTORY.json).
Assessments are Codex-authored inferences for independent review, not proof that
a vulnerability cannot be exploited. No remaining HIGH/CRITICAL occurrence has a
supported fixed version listed for the retained distribution packages.

| Advisory | Severity | Source packages | App occurrences | DB occurrences | Vendor status / fix |
| --- | --- | --- | ---: | ---: | --- |
| [CVE-2023-2953](https://security-tracker.debian.org/tracker/CVE-2023-2953) | HIGH | openldap | 0 | 1 | open; no listed supported fix |
| [CVE-2023-45853](https://security-tracker.debian.org/tracker/CVE-2023-45853) | CRITICAL | zlib | 0 | 1 | ignored; no listed supported fix |
| [CVE-2025-69720](https://security-tracker.debian.org/tracker/CVE-2025-69720) | HIGH | ncurses | 4 | 3 | open; no listed supported fix |
| [CVE-2026-107364](https://security-tracker.debian.org/tracker/CVE-2026-107364) | HIGH | krb5 | 0 | 4 | open; no listed supported fix |
| [CVE-2026-107494](https://security-tracker.debian.org/tracker/CVE-2026-107494) | HIGH | openssl | 3 | 0 | postponed; no listed supported fix |
| [CVE-2026-112315](https://security-tracker.debian.org/tracker/CVE-2026-112315) | HIGH | krb5 | 0 | 4 | open; no listed supported fix |
| [CVE-2026-112316](https://security-tracker.debian.org/tracker/CVE-2026-112316) | HIGH | krb5 | 0 | 4 | open; no listed supported fix |
| [CVE-2026-112317](https://security-tracker.debian.org/tracker/CVE-2026-112317) | HIGH | krb5 | 0 | 4 | open; no listed supported fix |
| [CVE-2026-112318](https://security-tracker.debian.org/tracker/CVE-2026-112318) | HIGH | krb5 | 0 | 4 | open; no listed supported fix |
| [CVE-2026-112319](https://security-tracker.debian.org/tracker/CVE-2026-112319) | HIGH | krb5 | 0 | 4 | open; no listed supported fix |
| [CVE-2026-112320](https://security-tracker.debian.org/tracker/CVE-2026-112320) | HIGH | krb5 | 0 | 4 | open; no listed supported fix |
| [CVE-2026-112321](https://security-tracker.debian.org/tracker/CVE-2026-112321) | HIGH | krb5 | 0 | 4 | open; no listed supported fix |
| [CVE-2026-112322](https://security-tracker.debian.org/tracker/CVE-2026-112322) | HIGH | krb5 | 0 | 4 | open; no listed supported fix |
| [CVE-2026-112323](https://security-tracker.debian.org/tracker/CVE-2026-112323) | HIGH | krb5 | 0 | 4 | open; no listed supported fix |
| [CVE-2026-118380](https://security-tracker.debian.org/tracker/CVE-2026-118380) | HIGH | krb5 | 0 | 4 | open; no listed supported fix |
| [CVE-2026-119079](https://security-tracker.debian.org/tracker/CVE-2026-119079) | HIGH | krb5 | 0 | 4 | open; no listed supported fix |
| [CVE-2026-119373](https://security-tracker.debian.org/tracker/CVE-2026-119373) | HIGH | sqlite3 | 1 | 0 | open; no listed supported fix |
| [CVE-2026-119374](https://security-tracker.debian.org/tracker/CVE-2026-119374) | HIGH | sqlite3 | 1 | 0 | open; no listed supported fix |
| [CVE-2026-119379](https://security-tracker.debian.org/tracker/CVE-2026-119379) | HIGH | sqlite3 | 1 | 0 | open; no listed supported fix |
| [CVE-2026-124709](https://security-tracker.debian.org/tracker/CVE-2026-124709) | HIGH | openssl | 3 | 0 | postponed; no listed supported fix |
| [CVE-2026-16742](https://security-tracker.debian.org/tracker/CVE-2026-16742) | HIGH | systemd | 2 | 4 | open, postponed; no listed supported fix |
| [CVE-2026-41992](https://security-tracker.debian.org/tracker/CVE-2026-41992) | HIGH | gzip | 0 | 1 | postponed; no listed supported fix |
| [CVE-2026-53613](https://security-tracker.debian.org/tracker/CVE-2026-53613) | HIGH | util-linux | 0 | 9 | open; no listed supported fix |
| [CVE-2026-53615](https://security-tracker.debian.org/tracker/CVE-2026-53615) | HIGH | util-linux | 0 | 9 | open; no listed supported fix |
| [CVE-2026-54369](https://security-tracker.debian.org/tracker/CVE-2026-54369) | HIGH | acl | 1 | 1 | open, postponed; no listed supported fix |
| [CVE-2026-6653](https://security-tracker.debian.org/tracker/CVE-2026-6653) | CRITICAL | libxml2 | 0 | 1 | postponed; no listed supported fix |
| [CVE-2026-71199](https://security-tracker.debian.org/tracker/CVE-2026-71199) | HIGH | krb5 | 0 | 4 | open; no listed supported fix |
| [CVE-2026-71200](https://security-tracker.debian.org/tracker/CVE-2026-71200) | HIGH | krb5 | 0 | 4 | open; no listed supported fix |
| [CVE-2026-74860](https://security-tracker.debian.org/tracker/CVE-2026-74860) | HIGH | libxml2 | 0 | 1 | postponed; no listed supported fix |
| [CVE-2026-76642](https://security-tracker.debian.org/tracker/CVE-2026-76642) | HIGH | util-linux | 9 | 0 | open; no listed supported fix |
| [CVE-2026-78408](https://security-tracker.debian.org/tracker/CVE-2026-78408) | HIGH | util-linux | 9 | 0 | open; no listed supported fix |
| [CVE-2026-78409](https://security-tracker.debian.org/tracker/CVE-2026-78409) | HIGH | util-linux | 9 | 0 | open; no listed supported fix |
| [CVE-2026-78410](https://security-tracker.debian.org/tracker/CVE-2026-78410) | HIGH | util-linux | 9 | 9 | open; no listed supported fix |
| [CVE-2026-85091](https://security-tracker.debian.org/tracker/CVE-2026-85091) | HIGH | zlib | 0 | 1 | open; no listed supported fix |
| [CVE-2026-86138](https://security-tracker.debian.org/tracker/CVE-2026-86138) | HIGH | libxml2 | 0 | 1 | postponed; no listed supported fix |
| [CVE-2026-86140](https://security-tracker.debian.org/tracker/CVE-2026-86140) | HIGH | libxml2 | 0 | 1 | postponed; no listed supported fix |
| [CVE-2026-86142](https://security-tracker.debian.org/tracker/CVE-2026-86142) | HIGH | libxml2 | 0 | 1 | postponed; no listed supported fix |
| [CVE-2026-86143](https://security-tracker.debian.org/tracker/CVE-2026-86143) | HIGH | libxml2 | 0 | 1 | postponed; no listed supported fix |
| [CVE-2026-86144](https://security-tracker.debian.org/tracker/CVE-2026-86144) | HIGH | libxml2 | 0 | 1 | postponed; no listed supported fix |
| [CVE-2026-9538](https://security-tracker.debian.org/tracker/CVE-2026-9538) | HIGH | perl | 1 | 4 | postponed; no listed supported fix |

## Critical findings

- **CVE-2026-6653 / libxml2:** required by PostgreSQL; Debian postpones the
  Bookworm fix. Trixie is also affected. Private DB networking, SCRAM, restricted
  roles and parameterized SQL reduce exposure but do not repair the library.
  Keep the release gate blocked pending a supported fix or separately reviewed decision.
- **CVE-2023-45853 / zlib:** Debian documents that the affected MiniZip code is
  not built into Bookworm zlib binaries. A narrow non-applicability exception is
  proposed for review only: owner **project owner/security reviewer (acceptance pending)**;
  review expiry **5 December 2026**. Rationale: vendor binary-build evidence plus
  absence of installed MiniZip. No ignore rule was added; this is not approval.

All other findings remain unaccepted. No blanket waiver is proposed. Re-scan
when vendor packages change, when runtime use changes, and before a release decision.

## Already-public history

Current-tree sanitization does not remove older public versions. The public base
contains historical workstation paths in eight Markdown files; preserve those
commits and handle any historical privacy remediation separately. No private JTP
commits were imported and no history rewrite or push is part of this milestone.
