"""Application entry point: builds the FastAPI app and wires its parts together."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import REPO_ROOT, get_settings
from app.events import router as events_router
from app.models import Base
from app.website import Website

WEBSITE_DIR = REPO_ROOT / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = create_async_engine(get_settings().async_database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    app.state.sessions = async_sessionmaker(engine, expire_on_commit=False)
    yield
    await engine.dispose()


app = FastAPI(title="Golden Hour", lifespan=lifespan)
app.include_router(events_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


if WEBSITE_DIR.is_dir():
    app.mount("/", Website(directory=WEBSITE_DIR, html=True))
