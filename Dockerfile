# syntax=docker/dockerfile:1
FROM python:3.15-slim-bookworm AS python-runtime

FROM python-runtime AS builder
COPY --from=ghcr.io/astral-sh/uv:python3.13-bookworm-slim /usr/local/bin/uv /usr/local/bin/uv
WORKDIR /app
ENV UV_HTTP_TIMEOUT=120
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates gcc libc6-dev make && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml uv.lock README.md LICENSE NOTICE ./
COPY src src
# All locked Git revisions are public. No credential mounts or build arguments.
RUN uv sync --frozen --no-dev --no-editable
# Notebook browser bundles are not part of this API runtime. Keep package licenses.
RUN rm -rf /app/.venv/share/jupyter
RUN --network=none .venv/bin/python -c "import turn_service.app"
COPY scripts/prepare_notices.py /build/prepare_notices.py
COPY .github/workflows/third-party-notices /build/notices
RUN --network=none .venv/bin/python /build/prepare_notices.py /build/output /build/notices

FROM python-runtime
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /build/output /usr/share/doc/turn-service/third-party
COPY LICENSE NOTICE /usr/share/doc/turn-service/
ARG SOURCE_SHA
LABEL org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.source="https://github.com/hyperme-sh/turn" \
      org.opencontainers.image.revision="${SOURCE_SHA}"
ENV PYTHONDONTWRITEBYTECODE=1
USER 65532:65532
CMD ["/app/.venv/bin/python", "-m", "turn_service.main"]
