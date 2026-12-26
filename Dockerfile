FROM node:22-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS packages
WORKDIR /app
RUN pip install --no-cache-dir "poetry>=2.2,<3"
COPY pyproject.toml poetry.lock ./
RUN POETRY_VIRTUALENVS_IN_PROJECT=true poetry install --only main --all-extras --no-root --no-cache

FROM python:3.12-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=packages /app/.venv .venv
COPY clipweaver/ clipweaver/
COPY --from=frontend /app/clipweaver/studio/static clipweaver/studio/static
# The user is set when the container starts and may have no home directory.
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    HF_HOME=/data/models \
    CLIPWEAVER_DATA_DIR=/data
USER 1000:1000
# Settings of its own, because config.json can contain paths of the host.
CMD ["sh", "-c", "[ -e /data/config.docker.json ] || echo '{}' > /data/config.docker.json; exec python -m clipweaver --app-config /data/config.docker.json studio --host 0.0.0.0 --no-browser"]
