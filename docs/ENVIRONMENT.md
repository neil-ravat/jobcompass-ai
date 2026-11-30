# Environment configuration

The container quick start generates separate random credentials with
`scripts/container_setup.py`; native `.env*` files are never loaded by Compose.
Use `--env-file /dev/null` consistently. See [the container runbook](CONTAINERS.md)
for secret-file permissions, backup, alternate ports and recovery.

Native development uses ignored mode-0600 profiles:

| File | Purpose |
| --- | --- |
| `.env` | API reader credentials and shared local settings |
| `.env.writer` | Ingestion writer's password-free URL and password |
| `.env.migrate` | Migration role connection |
| `.env.admin` | Explicit administrator-only provisioning/recovery |
| `.env.test` | Dedicated `_test` database credentials |
| `.env.frontend` | Only `JOBCOMPASS_API_URL` |

Use [.env.example](../.env.example) as a safe reference; never overwrite a working
private profile blindly. Native provisioning is documented in
[database security](DATABASE_SECURITY.md). Credentials belong in their dedicated
profile or mounted secret file, never in source, connection URLs, command-line
arguments, image layers or reports. The frontend never parses backend profiles.

| Setting | Purpose |
| --- | --- |
| `DATABASE_URL` | Selected role's password-free PostgreSQL URL |
| `PGPASSWORD` / `PGPASSWORD_FILE` | Native password / container-mounted password |
| `POSTGRES_PASSWORD_FILE` | Container DB administrator secret file |
| `TEST_DATABASE_URL`, `TEST_{MIGRATE,WRITER,READER}_URL` | Dedicated test-role URLs |
| `TEST_{MIGRATE,WRITER,READER}_PASSWORD[_FILE]` | Dedicated test-role passwords |
| `JOBCOMPASS_DATA_DIR`, `JOBCOMPASS_MODEL_CACHE` | Local snapshots and model cache |
| `JOBCOMPASS_HOST`, `JOBCOMPASS_PORT` | Native FastAPI loopback listener |
| `JOBCOMPASS_API_URL` | Streamlit backend HTTP URL |
| `JOBCOMPASS_FRONTEND_PORT` | Compose frontend host-loopback port |
| `JOBCOMPASS_CONTAINER_SECRETS`, `JOBCOMPASS_CONTAINER_SEED` | Private secret/optional genuine seed directories |
| `JOBCOMPASS_SEED_DIR` | Bootstrap input inside the container |
| `JOBCOMPASS_REFRESH_INTERVAL` | Worker loop interval; existing TTL/Retry-After rules still apply |
| `OPENAI_API_KEY[_FILE]`, `OPENAI_MODEL` | Optional LLM configuration; never required by core search or CI |
| `HIMALAYAS_API_KEY[_FILE]` | Optional source credential |
| `PYTHON_DOTENV_DISABLED` | Disable application profile loading |
| `JOBCOMPASS_CI` | Also prevents test configuration from reading `.env.test` |
| `HF_HUB_OFFLINE`, `HF_HUB_DISABLE_TELEMETRY` | Offline model behavior / telemetry control |

Files are parsed as data without shell evaluation or interpolation; exported
values win. Mounted secret-file values take precedence over plain password/key
values. Restart the affected process after a credential change. Changing a file
alone does not rotate an existing PostgreSQL role's password.

Optional OpenAI settings do not grant network access. The default containerized
API has no external network route and receives no OpenAI secret mount. Live LLM
calls are therefore unavailable in that configuration, even if a key is present
elsewhere on the host. This intentional isolation is unchanged; the optional
endpoint's missing-key response does not block core search.

CI creates its own random credentials in a temporary private directory, uses only
an isolated internal network and dedicated `jobcompass_test` database, and removes
its own resources afterward. It never mounts a developer `.env` file, real job
snapshot or model cache. See [CI verification](CI.md).

Before publication, inspect the intended Git tree/history and run redacted secret
scans. Current-file sanitization does not erase older public history. Never
force-push or rewrite shared history without explicit authorization.
