from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.exc import DBAPIError

from app.api.v1.endpoints import books, health
from app.core.config import get_settings
from app.core.db import db_unavailable_handler, make_engine, make_sessionmaker


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = make_engine(get_settings())
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)
    yield
    await engine.dispose()


app = FastAPI(title="Personal Bookshelf", lifespan=lifespan)
app.add_exception_handler(OSError, db_unavailable_handler)
app.add_exception_handler(DBAPIError, db_unavailable_handler)
app.include_router(books.router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1")
