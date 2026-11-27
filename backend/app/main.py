"""FlagAtlas Control Plane Backend Application."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.collector.collector import sync_flagsmith_state
from app.db.session import init_db
from app.routers import (
    access_graph,
    actions,
    ai,
    attack_surface,
    auth,
    collector,
    constellation,
    flags,
    flow,
    incidents,
    leaks,
    migrations,
    policies,
    preview,
    sandbox,
    targeting,
    timeline,
)

logger = logging.getLogger("flagatlas")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup and teardown lifecycle."""
    logger.info("Initializing FlagAtlas database...")
    init_db()
    try:
        logger.info("Performing initial Flagsmith sync...")
        sync_flagsmith_state(actor="startup")
    except Exception as exc:
        logger.warning(f"Initial Flagsmith sync deferred: {exc}")
    yield


app = FastAPI(
    title="FlagAtlas Control Plane",
    description="Security, Analysis, and Visualisation Control Plane for Self-Hosted Flagsmith",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS configuration for local React dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8100",
        "http://localhost:8100",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount all feature routers
app.include_router(auth.router)
app.include_router(flags.router)
app.include_router(collector.router)
app.include_router(timeline.router)
app.include_router(leaks.router)
app.include_router(policies.router)
app.include_router(actions.router)
app.include_router(ai.router)
app.include_router(flow.router)
app.include_router(attack_surface.router)
app.include_router(incidents.router)
app.include_router(constellation.router)
app.include_router(access_graph.router)
app.include_router(targeting.router)
app.include_router(sandbox.router)
app.include_router(preview.router)
app.include_router(migrations.router)


from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists() and (FRONTEND_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="frontend-assets")

    @app.get("/app", tags=["frontend"])
    @app.get("/app/{full_path:path}", tags=["frontend"])
    def serve_frontend_app(full_path: str = "") -> FileResponse:
        return FileResponse(FRONTEND_DIST / "index.html")


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "app": "FlagAtlas Control Plane", "version": "1.0.0"}


@app.get("/", tags=["system"])
def root() -> dict[str, str]:
    return {"message": "Welcome to FlagAtlas Control Plane API", "docs": "/docs", "dashboard": "/app"}
