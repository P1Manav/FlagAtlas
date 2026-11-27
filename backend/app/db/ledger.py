"""Append-only Hash-Chained Change History Ledger with Comprehensive Column Integrity."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from app.db.session import GENESIS_HASH, get_connection

LEDGER_VERSION = "v2"


def _canonical_json(data: Any) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)


def compute_entry_hash(
    seq: int,
    prev_hash: str,
    event_type: str,
    actor: str,
    details_str: str,
    timestamp: str = "",
    environment: str | None = None,
    flag_name: str | None = None,
    version: str = LEDGER_VERSION,
) -> str:
    """Compute deterministic SHA-256 hash for a ledger entry across all columns."""
    env_str = str(environment or "")
    flag_str = str(flag_name or "")
    # Version 2 canonical format binds every column into the cryptographic digest
    payload = f"{version}:{seq}:{prev_hash}:{timestamp}:{event_type}:{actor}:{flag_str}:{env_str}:{details_str}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def append_ledger_entry(
    event_type: str,
    actor: str = "system",
    environment: str | None = None,
    flag_name: str | None = None,
    details: dict[str, Any] | None = None,
    timestamp: str | None = None,
    existing_conn: Any = None,
) -> dict[str, Any]:
    """Append a new hash-chained block to the ledger under BEGIN IMMEDIATE concurrency lock."""
    close_when_done = False
    if existing_conn is not None:
        conn = existing_conn
    else:
        conn = get_connection()
        close_when_done = True
    try:
        # Wrap append in BEGIN IMMEDIATE to prevent race conditions and chain forking
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.cursor()
        cur.execute("SELECT seq, entry_hash FROM ledger ORDER BY seq DESC LIMIT 1")
        last_row = cur.fetchone()

        if last_row is None:
            seq = 1
            prev_hash = GENESIS_HASH
        else:
            seq = int(last_row["seq"]) + 1
            prev_hash = str(last_row["entry_hash"])

        ts = timestamp or datetime.now(timezone.utc).isoformat()
        det_map = details or {}
        details_str = _canonical_json(det_map)
        entry_hash = compute_entry_hash(
            seq=seq,
            prev_hash=prev_hash,
            event_type=event_type,
            actor=actor,
            details_str=details_str,
            timestamp=ts,
            environment=environment,
            flag_name=flag_name,
            version=LEDGER_VERSION,
        )

        cur.execute(
            """
            INSERT INTO ledger (version, seq, timestamp, event_type, actor, environment, flag_name, details, prev_hash, entry_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (LEDGER_VERSION, seq, ts, event_type, actor, environment, flag_name, details_str, prev_hash, entry_hash),
        )
        conn.commit()
        entry_id = cur.lastrowid
        return {
            "id": entry_id,
            "version": LEDGER_VERSION,
            "seq": seq,
            "timestamp": ts,
            "event_type": event_type,
            "actor": actor,
            "environment": environment,
            "flag_name": flag_name,
            "details": det_map,
            "prev_hash": prev_hash,
            "entry_hash": entry_hash,
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        if close_when_done:
            conn.close()


def get_ledger_entries(limit: int = 1000, ascending: bool = True) -> list[dict[str, Any]]:
    """Retrieve ledger entries."""
    order = "ASC" if ascending else "DESC"
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(f"SELECT * FROM ledger ORDER BY seq {order} LIMIT ?", (limit,))
        rows = cur.fetchall()
        entries: list[dict[str, Any]] = []
        for r in rows:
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
                }
            )
        return entries
    finally:
        conn.close()


def verify_ledger_chain() -> dict[str, Any]:
    """Verify cryptographic SHA-256 chain linkage and content integrity across all columns."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM ledger ORDER BY seq ASC")
        rows = cur.fetchall()
        if not rows:
            return {"valid": True, "count": 0, "head": None}

        expected_prev = GENESIS_HASH
        for idx, row in enumerate(rows):
            seq = row["seq"]
            prev_hash = row["prev_hash"]
            entry_hash = row["entry_hash"]
            event_type = row["event_type"]
            actor = row["actor"]
            details_str = row["details"]
            ts = row["timestamp"]
            env = row["environment"]
            flag = row["flag_name"]
            # Handle legacy row if version column not present
            row_keys = row.keys() if hasattr(row, "keys") else []
            version = row["version"] if "version" in row_keys else LEDGER_VERSION

            if prev_hash != expected_prev:
                return {
                    "valid": False,
                    "error": f"Chain link broken at seq {seq}: prev_hash={prev_hash} != expected={expected_prev}",
                    "broken_at_seq": seq,
                }

            recomputed = compute_entry_hash(
                seq=seq,
                prev_hash=prev_hash,
                event_type=event_type,
                actor=actor,
                details_str=details_str,
                timestamp=ts,
                environment=env,
                flag_name=flag,
                version=version,
            )

            # Fallback check for pre-v2 legacy hashes
            if recomputed != entry_hash:
                legacy_payload = f"{seq}:{prev_hash}:{event_type}:{actor}:{details_str}"
                legacy_hash = hashlib.sha256(legacy_payload.encode("utf-8")).hexdigest()
                if legacy_hash != entry_hash:
                    return {
                        "valid": False,
                        "error": f"Block content tampered at seq {seq}: computed={recomputed} != recorded={entry_hash}",
                        "broken_at_seq": seq,
                    }

            expected_prev = entry_hash

        return {"valid": True, "count": len(rows), "head": expected_prev}
    finally:
        conn.close()
