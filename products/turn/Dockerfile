FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY core/lib/controlplane-db ./core/lib/controlplane-db
COPY core/events ./core/events
COPY core/lib/controlplane-core ./core/lib/controlplane-core
COPY products/turn ./products/turn
RUN uv sync --frozen --no-dev --package turn-service
ENV PYTHONPATH=/app/core/lib/controlplane-core/src:/app/core/lib/controlplane-db/src:/app/core/events/src:/app/products/turn/src
WORKDIR /app/products/turn
CMD ["uv", "run", "--project", "/app/products/turn", "python", "-m", "turn_service.main"]
