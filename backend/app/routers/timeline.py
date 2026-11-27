"""Timeline Router for Hash-Chained Ledger Verification, Pagination, and Playback."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import get_current_user
from app.config import WORKSPACE_ROOT
from app.db.ledger import verify_ledger_chain
from app.db.session import get_connection

router = APIRouter(prefix="/api/timeline", tags=["timeline"])


@router.get("")
def get_timeline(
    limit: int = Query(50),
    environment: str | None = Query(None),
    env: str | None = Query(None),
    before_seq: int | None = Query(None),
    after_seq: int | None = Query(None),
    current_user: str = Depends(get_current_user),
) -> dict[str, Any]:
    """Return latest hash-chained ledger events in chronological order, with SQL environment filtering and pagination."""
    if limit <= 0:
        return {"entries": [], "timeline": [], "events": [], "items": [], "count": 0}

    target_env = (environment or env or "").strip().lower()

    where_clauses: list[str] = []
    params: list[Any] = []

    if target_env:
        if target_env in ("development", "staging", "production", "dev", "prod"):
            where_clauses.append("(LOWER(environment) = ? OR LOWER(environment) IN ('multiple', 'all') OR environment IS NULL)")
        else:
            where_clauses.append("LOWER(environment) = ?")
        params.append(target_env)

    if before_seq is not None:
        where_clauses.append("seq < ?")
        params.append(before_seq)

    if after_seq is not None:
        where_clauses.append("seq > ?")
        params.append(after_seq)

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    query = f"SELECT * FROM ledger {where_sql} ORDER BY seq DESC LIMIT ?"
    params.append(limit)

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(query, tuple(params))
        desc_rows = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    # Reverse rows to chronological order (seq ascending) for timeline playback
    chrono_rows = list(reversed(desc_rows))

    entries: list[dict[str, Any]] = []
    for r in chrono_rows:
        try:
            det = json.loads(r["details"])
        except Exception:
            det = {}

        entries.append(
            {
                "id": r["id"],
                "seq": r["seq"],
                "timestamp": r["timestamp"],
                "event_type": r["event_type"],
                "actor": r["actor"],
                "environment": r["environment"],
                "flag_name": r["flag_name"],
                "details": det,
                "prev_hash": r["prev_hash"],
                "entry_hash": r["entry_hash"],
                "hash": r["entry_hash"],
            }
        )

    return {
        "entries": entries,
        "timeline": entries,
        "events": entries,
        "items": entries,
        "count": len(entries),
        "oldest_seq": entries[0]["seq"] if entries else None,
        "newest_seq": entries[-1]["seq"] if entries else None,
    }


@router.post("/verify")
def verify_timeline(
    target: str = Query("live", description="'live' for active DB or 'tamper_copy' for Scenario 8 copy"),
    current_user: str = Depends(get_current_user),
) -> dict[str, Any]:
    """Cryptographically verify SHA-256 hash chain integrity across all columns from genesis block."""
    if target == "tamper_copy":
        copy_path = WORKSPACE_ROOT / ".runtime" / "flagatlas_tamper_copy.db"
        if not copy_path.exists():
            raise HTTPException(
                status_code=404,
                detail="Tamper demo copy (.runtime/flagatlas_tamper_copy.db) not found. Run Scenario 8 first.",
            )
        result = verify_ledger_chain(db_path=str(copy_path))
        result["target"] = "tamper_copy"
        return result
    result = verify_ledger_chain()
    result["target"] = "live"
    return result
