"""FlagAtlas Control Plane Backend Application."""

from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.collector.collector import sync_flagsmith_state
from app.config import settings
from app.db.session import init_db
from app.policy.engine import evaluate_policies
from app.routers import (
    access_graph,
    actions,
    ai,
    attack_surface,
    auth,
    collector,
    constellation,
    experiments,
    flags,
    flow,
    incidents,
    leaks,
    migrations,
    policies,
    preview,
    sandbox,
    setup,
    targeting,
    timeline,
)
from app.routers.flags import warm_deps_cache
from app.self_flags import refresh_self_flags
from app.diagrams.mermaid_export import diagrams_router

logger = logging.getLogger("flagatlas")


async def _background_poller() -> None:
    """Poll Flagsmith self-flags every ~10s and full snapshots every ~30s off the event loop."""
    ticks = 0
    while True:
        await asyncio.sleep(10)
        ticks += 1
        try:
            await asyncio.to_thread(refresh_self_flags)
        except Exception as exc:
            logger.warning("Background self-flags refresh failed: %s", exc)
        if ticks % 3 == 0:
            try:
                await asyncio.to_thread(sync_flagsmith_state, actor="collector:poll")
                await asyncio.to_thread(evaluate_policies, auto_revert_enabled=True)
            except Exception as exc:
                logger.warning("Background collector poll failed: %s", exc)
        if ticks % 18 == 0:
            try:
                await asyncio.to_thread(warm_deps_cache, force=True)
            except Exception as exc:
                logger.warning("Background deps cache refresh failed: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup and teardown lifecycle."""
    logger.info("Initializing FlagAtlas database...")
    init_db()
    try:
        logger.info("Performing initial Flagsmith sync...")
        sync_flagsmith_state(actor="startup")
        warm_deps_cache()
    except Exception as exc:
        logger.warning(f"Initial Flagsmith sync deferred: {exc}")
    try:
        refresh_self_flags()
    except Exception as exc:
        logger.warning(f"Initial self-flags sync deferred: {exc}")

    poller_task = asyncio.create_task(_background_poller())
    try:
        yield
    finally:
        poller_task.cancel()
        with suppress(asyncio.CancelledError):
            await poller_task


app = FastAPI(
    title="FlagAtlas Control Plane",
    description="Security, Analysis, and Visualisation Control Plane for Self-Hosted Flagsmith",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS configuration for local React dashboard
cors_origins_env = os.environ.get("FLAGATLAS_CORS_ORIGINS")
if cors_origins_env:
    cors_origins = [o.strip() for o in cors_origins_env.split(",") if o.strip()]
else:
    cors_origins = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8100",
        "http://localhost:8100",
    ]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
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
app.include_router(experiments.router)
app.include_router(migrations.router)
app.include_router(setup.router)
app.include_router(diagrams_router)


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
def health_check() -> dict[str, Any]:
    return {
        "status": "ok",
        "app": "FlagAtlas Control Plane",
        "version": "1.0.0",
        "public_demo": bool(settings.flagatlas_public_demo),
    }


@app.get("/", tags=["system"])
def root() -> dict[str, str]:
    return {"message": "Welcome to FlagAtlas Control Plane API", "docs": "/docs", "dashboard": "/app"}
