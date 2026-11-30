# Existing shadow-package update — outside JC6D scope

This is a separate record of an existing finding, not an authorization to patch it.

Both final application image architectures still contain `login.defs` and `passwd`
version `1:4.17.4-2`, from Debian's `shadow` source package. Trivy 0.76.2 reports
CVE-2026-135901 at UNKNOWN severity on both packages: two occurrences of one
advisory ID per architecture. The supported Trixie fix is `1:4.17.4-2+deb13u1`.

[Debian's advisory](https://security-tracker.debian.org/tracker/CVE-2026-135901)
identifies a `newgidmap` security fix. Package/source matching does not demonstrate
that this particular helper is exposed by the application. No applicability
exception or risk acceptance is inferred from that distinction.

This fixed version was already listed in JC6C; it is not newly discovered in JC6D.
The application filesystem layer digests and package inventory remain identical
to JC6C. No shadow-package update, dependency upgrade, scanner exception or
severity change was performed. UNKNOWN findings remain in the scan JSON even
though the existing gate fails only on HIGH/CRITICAL findings.

Any patch or advisory-specific decision requires separate manager authorization.
JC6D changes only PostgreSQL zlib1g and does not broaden into this package family.
