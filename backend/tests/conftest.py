import os

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.db import make_sessionmaker
from app.main import app
from app.models.book import Base


@pytest.fixture(scope="session")
async def engine():
    # create_all is fine here: this is the throwaway test DB, never the app DB.
    engine = create_async_engine(os.environ["TEST_DATABASE_URL"])
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.execute(text("DROP TYPE IF EXISTS book_status"))
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def client(engine):
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE books"))
    # ASGITransport skips lifespan, so wire the test engine in directly.
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test/api/v1") as c:
        yield c
