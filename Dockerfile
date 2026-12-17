# syntax=docker/dockerfile:1
# The locked Python 3.15 orjson wheel requires glibc 2.39 or newer.
FROM python:3.15-slim-trixie AS python-runtime

FROM python-runtime AS native-wheels
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev make && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.13.17@sha256:8378047194bd6f361220fb1a9af9cebb3f348ae967f2c7d5997d47fc3dd64fe9 /uv /usr/local/bin/uv
WORKDIR /native
ENV UV_PYTHON_DOWNLOADS=never UV_NO_CACHE=1
COPY uv.lock ./
COPY scripts/fetch-locked-native-sources.py scripts/native-build-requirements.txt ./
RUN uv venv /native/tools \
    && uv pip sync --no-build --require-hashes --python /native/tools/bin/python native-build-requirements.txt \
    && python fetch-locked-native-sources.py \
    && mkdir wheels \
    && chown 65532:65532 wheels
USER 65532:65532
RUN --network=none set -eu; \
    for source in ckzg-2.1.8 zstandard-0.25.0; do \
        uv build --wheel --offline --no-build-isolation --python /native/tools/bin/python \
            --out-dir /native/wheels "/native/$source.tar.gz"; \
        set -- /native/wheels/"$source"-*.whl; \
        test "$#" -eq 1; test -f "$1"; test ! -L "$1"; \
    done

FROM python-runtime AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13.17@sha256:8378047194bd6f361220fb1a9af9cebb3f348ae967f2c7d5997d47fc3dd64fe9 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_HTTP_TIMEOUT=120
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml uv.lock README.md LICENSE NOTICE ./
COPY src src
COPY scripts/locked-wheel-packages.py /tmp/locked-wheel-packages.py
COPY --from=native-wheels /native/wheels/*.whl /native-wheels/
# Only this project and locked public owner sources can build from source here.
RUN wheel_packages="$(python /tmp/locked-wheel-packages.py)" \
    && UV_NO_BUILD_PACKAGE="$wheel_packages" uv sync --frozen --no-dev --no-editable --no-install-package ckzg --no-install-package zstandard
RUN --network=none uv pip install --python .venv/bin/python --no-index --no-build --no-deps /native-wheels/*.whl \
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
