"""Application entry point: builds the FastAPI app and wires its parts together."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from dbos import DBOS
from fastapi import FastAPI

from app.city.gateway import close_gateway, open_gateway
from app.config import REPO_ROOT, get_settings
from app.engine import resume_runs
from app.events import router as events_router
from app.rules.warmup import learn_rules
from app.store.database import close_database, open_database
from app.website import Website

WEBSITE_DIR = REPO_ROOT / "frontend" / "dist"
logging.getLogger("httpx").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    await open_database(settings.async_database_url)
    open_gateway()
    # One fixed version, so that a new deployment finishes what the old one started.
    DBOS(
        config={
            "name": "golden-hour",
            "system_database_url": settings.workflow_database_url,
            "application_version": "1",
            "log_level": "WARNING",
        }
    )
    DBOS.launch()
    background = [asyncio.create_task(resume_runs()), asyncio.create_task(learn_rules())]
    yield
    for task in background:
        task.cancel()
    DBOS.destroy()
    await close_gateway()
    await close_database()


app = FastAPI(title="Golden Hour", lifespan=lifespan)
app.include_router(events_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


if WEBSITE_DIR.is_dir():
    app.mount("/", Website(directory=WEBSITE_DIR, html=True))
