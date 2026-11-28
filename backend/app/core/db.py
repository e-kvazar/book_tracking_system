import logging
from collections.abc import AsyncIterator

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings

DB_UNAVAILABLE = "Database unavailable."
log = logging.getLogger(__name__)


def make_engine(settings: Settings) -> AsyncEngine:
    return create_async_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
    )


def make_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessionmaker() as session:
        yield session


def is_db_unavailable(exc: Exception) -> bool:
    # asyncpg raises raw OSError (DNS failure, refused, timeout) when it cannot connect.
    # ponytail: any OSError counts; the DB is the only I/O this app does.
    if isinstance(exc, OSError):
        return True
    if isinstance(exc, DBAPIError):
        sqlstate = getattr(exc.orig, "sqlstate", None) or ""
        # 08xxx = connection exception, 57P0x = server shutting down / starting up.
        return exc.connection_invalidated or sqlstate.startswith(("08", "57P0"))
    return False


async def db_unavailable_handler(request: Request, exc: Exception) -> JSONResponse:
    if not is_db_unavailable(exc):
        raise exc  # a genuine bug: let it become a 500
    log.warning("Database unavailable: %r", exc)
    return JSONResponse({"detail": DB_UNAVAILABLE}, status_code=503)
