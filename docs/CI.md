# Automated quality assurance — JTP-JC-6

The workflows are prepared and tested locally. **There is no verified hosted
GitHub Actions run yet.** Pushing this candidate requires explicit authorization;
no workflow deploys an application or publishes an image.

## Workflows and trust boundaries

| Workflow/job | Checks |
| --- | --- |
| `quality.yml` / quality | Locked install; Ruff correctness lint; resolved Compose policy; sanitized tree audit; actionlint; offline non-DB regressions |
| `quality.yml` / source-security | Redacted Gitleaks across history reachable from HEAD; pip-audit on hashed locked requirements |
| `containers.yml` / linux-amd64 | Linux image builds; disposable PostgreSQL/pgvector; native dependency imports; full suite including role denials; runtime image advisories |

Triggers are pull requests to main, pushes to main/codex branches, and manual
workflow dispatch. Permissions are only `contents: read`; checkout does not persist
credentials. There is no `pull_request_target`, deployment, registry login, write
permission or provider secret. Artifacts are restricted to test XML and redacted
security JSON with seven-day retention, never environment files, database dumps,
model weights, screenshots or real job caches.

GitHub Actions uses `ubuntu-24.04`, an x64 runner according to
[GitHub's runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).
Local Linux AMD64 execution used Docker Desktop emulation on an ARM64 Mac; that
is distinct from native hosted AMD64. Linux ARM64 was also exercised locally.
No hosted runner platform is claimed verified until its actual run is inspected.

Reviewed immutable workflow pins:

- checkout v7.0.1: `3d3c42e5aac5ba805825da76410c181273ba90b1`
- setup-uv v10.4.0: `1db35dd8eee11c5894872e0b383ae6c406cf738d`
- upload-artifact v7.0.2: `cf430e030ddbb5b0abf93d22962f4752f3646cd9`
- uv 0.13.10; hosted Python 3.14.10; Ruff 0.17.6; pip-audit 2.10.1.
- actionlint 1.7.12, Gitleaks 8.30.1, Trivy 0.76.2: official release asset URLs and
  SHA-256 values are committed in `ci/tools.json`. The installer verifies bytes
  before installing the requested binary. It never executes a remote shell script.

Ruff checks E4/E7/E9/F correctness rules. Legacy compact-line style (E701/E702)
is permitted; import-order exceptions are limited to files that deliberately
configure the environment/import path first. This milestone does not reformat
or redesign the application. Actionlint validates workflow expressions/schema;
its optional ShellCheck integration is disabled, so ShellCheck coverage is not
claimed. Existing recommendation code is preserved apart from unused imports.

## Isolation and database verification

`ci/run_integration.py` builds the application, test and derived PostgreSQL images for the requested
architecture. It generates a random project name and rejects an existing project
before creating any resources. Credentials are generated inside a private
temporary directory and supplied only as file mounts.

The CI overlay starts only the DB and one-off bootstrap, then the test runner.
The database is `jobcompass_test` on tmpfs, with separate test reader/writer/migrate
roles using the existing provisioning module. Bootstrap has admin credentials;
the test process does not. The harness rejects fewer than 310 executed tests,
fewer than 38 permission tests or 43 database tests, any skipped test, failure or error, or a non-internal
network. No application database URL or local `.env.test` is loaded in CI mode.

The test container has no external route, no published port, no real seed/model
mount and no Docker socket. HTTP/provider calls are mocked by the existing test
fixtures. HF offline mode is explicit. No refresh worker is started. Synthetic
jobs remain in tests/the disposable test DB only. Cleanup targets only the new,
randomly named CI project, not a development or unrelated Compose project.

JUnit XML uses a temporary bind-mounted results directory because tmpfs disappears
when its container stops. The private parent is 0700; the results child permits the
non-root container UID to write. Only XML is copied out before temporary cleanup.
One-off test containers are removed after writing the bind-mounted XML, avoiding
redundant Compose cleanup diagnostics. The Dockerfile test target includes test/CI helpers, while the application target
excludes tests and removes unused uv, its cache and global pip tooling.

Model **dependencies** (FastEmbed/ONNX Runtime and platform-specific wheels) install
from the lockfile during builds. A CPU provider/import probe executes without model
weights. No model is downloaded or real inference run in CI; semantic unit tests
mock embedding output and real SQL tests verify vector storage/queries. A live
model/browser/source acceptance run remains a separate permitted local exercise.

## Reproduce the checks

Run from the candidate checkout with Docker running. Commands do not require a
provider key or native PostgreSQL installation:

```bash
python3 ci/install_tools.py uv actionlint gitleaks trivy
data/ci/tools/uv sync --locked --all-extras --group qa
data/ci/tools/uv run --locked --group qa ruff check .
data/ci/tools/actionlint -shellcheck=""
python3 ci/check_compose.py
python3 ci/check_publication.py
data/ci/tools/uv run --locked --all-extras --group qa python -m pytest -q -ra -m 'not database'
python3 ci/run_integration.py --platform linux/amd64
python3 ci/run_integration.py --platform linux/arm64

data/ci/tools/gitleaks git . --log-opts=HEAD --redact=100
# Audit exact hashes/markers from the lockfile; no unpinned resolution:
data/ci/tools/uv export --locked --all-extras --group qa --no-emit-project \
  --format=requirements-txt -o data/ci/requirements.txt
data/ci/tools/uv run --locked --all-extras --group qa pip-audit \
  --require-hashes --disable-pip -r data/ci/requirements.txt \
  -f json -o data/ci/reports/dependencies.json
python3 ci/scan_images.py --platform linux/amd64
```

Reports and build logs remain under ignored `data/ci/reports`. The disposable DB
is cleaned automatically even after a test failure; its generated credentials are
removed. Locally built image tags are retained for inspection. Package installs,
release downloads and vulnerability databases require network access; test execution
is isolated from external services. GitHub run execution is not simulated by
these commands.

## Security gates and findings

- Gitleaks findings fail the source-security job; output is fully redacted.
- Any pip-audit finding fails the dependency step. Its PyPI advisory coverage can
  differ from Trivy's OS, language-package and vendored-component coverage.
- Trivy records **all** severities for both application and PostgreSQL images.
  Any HIGH/CRITICAL finding fails the image gate, including unfixed advisories.
  There are no blanket ignore rules or `continue-on-error` bypasses. Scanner errors
  and platform mismatches also fail; execution alone never means an image is safe.
- JTP-JC-6A scans the exact locally built application and PostgreSQL images under
  architecture-specific tags, records immutable image IDs, and asserts the platform.
  The upstream PostgreSQL base remains digest-pinned in `Dockerfile.postgres`.
  Initial JC6 upstream-image selection caught an ARM64/AMD64 mismatch; no result
  is accepted merely because the scanner was given a platform flag.
- Compose policy rejects elevated privileges, host namespaces/socket mounts,
  public database/backend ports, root users, incorrect role/secret scopes and
  external routing for the private networks. Seventeen focused regression tests
  exercise that policy.

See [actual findings and remaining remediation](CI_SECURITY_FINDINGS.md). Known
image advisories are a release gate, not hidden by the passing application tests.
No automated suppression or broad OS/database replacement was applied to make the
scan green. A future exception must identify its advisory/package, applicability,
owner, justification and review expiry; it must not be a blanket waiver.

## Sanitized publication strategy

The integration branch starts directly at public main
`4cac28ed9b56bb2c65fd2bb93a9550155307926b`, verified read-only against the remote.
Reviewed source/configuration/tests were imported as file changes. Private JTP
commits are not parents or merged ancestors. Original private branches/checkpoints
remain intact in the original checkout.

The new tip removes historical milestone-manager reports/directives and replaces
the README/status documentation with a concise public version. Credential/runtime
files are excluded. Current-tree privacy checks do not prove that history is clean:
eight Markdown files in the **already public base history** contain workstation
paths. Those existing public commits are preserved as required. Removing those old
versions would require a separately authorized history-remediation decision.

After outstanding image findings are reviewed/remediated and publication is
explicitly authorized, push only this sanitized branch as an ordinary branch/PR.
Do not push private development branches, all refs or tags; never force-push main.
Inspect actual hosted job outcomes/artifacts on that exact candidate commit before
marking hosted CI verified. Branch protection/required checks and any merge remain
separate authorized actions. There is no automatic cloud deployment.
