# syntax=docker/dockerfile:1
# The locked Python 3.15 orjson wheel requires glibc 2.39 or newer.
FROM python:3.15-slim-trixie AS python-runtime

FROM python-runtime AS ckzg-wheel
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev make && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.11.26 /uv /usr/local/bin/uv
WORKDIR /ckzg
ENV UV_PYTHON_DOWNLOADS=never UV_NO_CACHE=1
COPY uv.lock ./
COPY scripts/fetch-locked-ckzg.py scripts/ckzg-build-requirements.txt ./
RUN uv venv /ckzg/tools \
    && uv pip sync --no-build --require-hashes --python /ckzg/tools/bin/python ckzg-build-requirements.txt \
    && python fetch-locked-ckzg.py \
    && mkdir wheels \
    && chown 65532:65532 wheels
USER 65532:65532
RUN --network=none set -eu; \
    set -- /ckzg/ckzg-*.tar.gz; \
    source_name=${1##*/}; \
    uv build --wheel --offline --no-build-isolation --python /ckzg/tools/bin/python --out-dir /ckzg/wheels "$1"; \
    set -- /ckzg/wheels/*.whl; \
    test "$#" -eq 1; test -f "$1"; test ! -L "$1"; \
    case "${1##*/}" in "${source_name%.tar.gz}"-*.whl) ;; *) exit 1 ;; esac

FROM python-runtime AS builder
COPY --from=ghcr.io/astral-sh/uv:0.11.26 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_HTTP_TIMEOUT=120
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml uv.lock README.md LICENSE NOTICE ./
COPY src src
COPY scripts/locked-wheel-packages.py /tmp/locked-wheel-packages.py
COPY --from=ckzg-wheel /ckzg/wheels/ckzg-*.whl /ckzg-wheel/
# Only this project and locked public owner sources can build from source here.
RUN wheel_packages="$(python /tmp/locked-wheel-packages.py)" \
    && UV_NO_BUILD_PACKAGE="$wheel_packages" uv sync --frozen --no-dev --no-editable --no-install-package ckzg
RUN --network=none uv pip install --python .venv/bin/python --no-index --no-build --no-deps /ckzg-wheel/*.whl \
    && uv pip check --python .venv/bin/python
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
