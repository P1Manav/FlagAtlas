"""Migration Gatekeeper Router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.auth import get_current_user
from app.migrations_gatekeeper.checker import get_migration_statuses

router = APIRouter(prefix="/api/migrations", tags=["migrations"])


@router.get("/status")
def get_migrations_status(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return flag-to-database-migration dependencies and applied status."""
    statuses = get_migration_statuses()
    return {
        "migrations": statuses,
        "items": statuses,
        "results": statuses,
        "total": len(statuses),
    }
