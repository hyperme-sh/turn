import pytest
from turn_service.app import create_app


async def test_sql_free_startup(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    app = create_app()
    async with app.router.lifespan_context(app):
        assert not hasattr(app.state, "async_engine")
