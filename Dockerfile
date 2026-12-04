FROM python:3.14-slim@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604 AS runtime
# Supported Debian security fixes; fail rather than silently select another version.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       libzstd1=1.5.7+dfsg-1+deb13u1 \
       libssl3t64=3.5.10-1~deb13u1 \
       openssl=3.5.10-1~deb13u1 \
       openssl-provider-legacy=3.5.10-1~deb13u1 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra postgres --extra semantic --extra frontend \
    && groupadd --gid 10001 jobcompass \
    && useradd --uid 10001 --gid 10001 --create-home jobcompass \
    && mkdir /data /models && chown 10001:10001 /data /models
COPY jobcompass ./jobcompass
COPY migrations ./migrations
COPY frontend ./frontend
COPY .streamlit/config.toml ./.streamlit/config.toml
ENV PATH="/app/.venv/bin:$PATH" JOBCOMPASS_DATA_DIR=/data JOBCOMPASS_MODEL_CACHE=/models PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 XDG_CACHE_HOME=/tmp/cache PYTHON_DOTENV_DISABLED=1
USER 10001:10001
CMD ["python", "-m", "uvicorn", "jobcompass.api:app", "--host", "0.0.0.0", "--port", "8000"]

FROM runtime AS test
USER root
RUN uv sync --frozen --all-extras
COPY tests ./tests
COPY ci ./ci
COPY scripts/container_setup.py ./scripts/container_setup.py
USER 10001:10001
CMD ["python", "-m", "pytest", "tests/test_database.py", "tests/test_database_permissions.py", "-q", "-ra", "-p", "no:cacheprovider"]

FROM runtime AS application
USER root
# Build tools and their cached wheels are not needed to serve requests.
RUN /usr/local/bin/python -m pip uninstall -y pip \
    && rm -f /usr/local/bin/uv && rm -rf /root/.cache/uv
USER 10001:10001
