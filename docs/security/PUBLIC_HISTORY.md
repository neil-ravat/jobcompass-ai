# Preserved public-history privacy record

The sanitized candidate descends from public main
`4cac28ed9b56bb2c65fd2bb93a9550155307926b`. Original private JTP checkpoints remain
on separate local branches and are not ancestors of this candidate. New commits
use non-private author metadata; credential/runtime files are excluded.

A read-only audit of the already-public base found historical workstation paths
in these eight files (the private path strings are deliberately not repeated):

- `MILESTONE_1_REPORT.md`
- `README.md`
- `reports/FINAL_STABILIZATION.md`
- `reports/FRONTEND_F1.md`
- `reports/FRONTEND_F1_POLISH.md`
- `reports/GITHUB_PUBLICATION.md`
- `reports/PHASE_4.md`
- `reports/SECURITY_ENVIRONMENT.md`

Those commits are preserved as required. Current-tree sanitization removes the
paths at the candidate tip; it does not erase their earlier public versions.
Removing historical public information requires a separate remediation decision.
No force-push, public-history rewrite or private-branch import is authorized here.
Gitleaks results concern credential detection, not complete personal-information
or privacy detection. Push only the reviewed candidate branch after explicit
publication authorization, never all refs/tags or original private branches.
