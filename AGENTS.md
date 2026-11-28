# JobCompass working agreement

- Preserve real permitted API listings, provenance, attribution, expiry handling
  and source refresh limits. Synthetic job responses belong only in tests.
- Keep database administration, migrations, ingestion and reader credentials
  separate. Never commit secrets, local data, model artifacts or private logs.
- Implement one authorized milestone at a time. Do not redesign recommendation
  algorithms or add sources/frameworks without an explicit requirement.
- Run locked tests and targeted verification. Distinguish mocked provider tests,
  real SQL tests, local container execution and actual hosted CI evidence.
- CI must use a disposable database and ephemeral credentials, never the user's
  application database. No provider calls, real job seeds or model downloads.
- Produce a Markdown handoff after each major milestone, including requirements,
  changes, files/functions, exact test results, limitations, architecture choices,
  authorship, interview concepts and next work. End with
  "Evidence Needed for Verification". Never fabricate results or commits.
- Keep local implementation checkpoints. Do not push, deploy, rewrite shared
  history or advance to another milestone without authorization.
- Current scope and stopping conditions are in IMPLEMENTATION_PLAN.md.
