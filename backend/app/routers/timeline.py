"""Timeline Router for Hash-Chained Ledger Verification and Playback."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, Query

from app.auth import get_current_user
from app.db.ledger import verify_ledger_chain
from app.db.session import get_connection

router = APIRouter(prefix="/api/timeline", tags=["timeline"])


@router.get("")
def get_timeline(
    limit: int = Query(50),
    environment: str | None = Query(None),
    env: str | None = Query(None),
    current_user: str = Depends(get_current_user),
) -> dict[str, Any]:
    """Return ordered hash-chained ledger events with prev_hash -> entry_hash linkage."""
    if limit <= 0:
        return {"entries": [], "timeline": [], "events": [], "count": 0}

    target_env = (environment or env or "").strip().lower()

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM ledger ORDER BY seq ASC LIMIT ?", (limit,))
        rows = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    entries: list[dict[str, Any]] = []
    for r in rows:
        try:
            det = json.loads(r["details"])
        except Exception:
            det = {}

        row_env = str(r.get("environment") or "").lower()
        if target_env:
            # Check if environment matches
            env_in_details = False
            if isinstance(det, dict):
                states = det.get("states") or det.get("new_states") or {}
                if target_env in [str(k).lower() for k in states.keys()]:
                    env_in_details = True
            if row_env != target_env and not env_in_details:
                continue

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
    }


@router.post("/verify")
def verify_timeline(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Cryptographically verify SHA-256 hash chain integrity from genesis block."""
    result = verify_ledger_chain()
    return result
