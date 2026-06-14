"""Nostos — application entrypoint.

A slim orchestrator: configure logging, register middleware and routers, mount
the web UI, and bootstrap the admin account on first boot. Heavy lifting lives
in providers/, agent/, services/, and routes/.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from nostos import __version__
from nostos.config import get_settings
from nostos.core import auth
from nostos.core.database import SessionLocal, init_db
from nostos.routes import agent_routes, auth_routes, chat_routes, memory_routes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("nostos")

_WEB_DIR = Path(__file__).resolve().parent.parent / "web"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.ensure_dirs()
    init_db()
    db = SessionLocal()
    try:
        auth.bootstrap_admin(db)
    finally:
        db.close()
    logger.info("Nostos v%s ready on %s:%s", __version__, settings.app_bind, settings.app_port)
    yield


app = FastAPI(
    title="Nostos",
    description="A self-hosted, local-first AI workspace.",
    version=__version__,
    lifespan=lifespan,
)

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Accept", "Authorization", "Content-Type", "X-Auth-Token"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)

app.include_router(auth_routes.router)
app.include_router(chat_routes.router)
app.include_router(memory_routes.router)
app.include_router(agent_routes.router)


@app.get("/health", tags=["meta"])
def health():
    return {"status": "ok", "version": __version__}


@app.get("/", include_in_schema=False)
def index():
    index_file = _WEB_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"service": "nostos", "docs": "/docs"}


if (_WEB_DIR / "static").exists():
    app.mount("/static", StaticFiles(directory=_WEB_DIR / "static"), name="static")
