"""Action Service: The Sole Component Authorized to Mutate Flagsmith."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status

from app.collector.client import FlagsmithAdminClient
from app.db.ledger import append_ledger_entry
from app.db.session import get_connection
from app.migrations_gatekeeper.checker import is_flag_migration_safe

admin_client = FlagsmithAdminClient()


def _canonical_json(data: Any) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)


def compute_diff_hash(payload: dict[str, Any]) -> str:
    serialized = _canonical_json(payload)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def preview_action(
    feature_state_id: int,
    environment: str,
    enabled: bool,
    feature_state_value: Any = None,
    reason: str = "",
) -> dict[str, Any]:
    """Generate preview diff without mutating Flagsmith."""
    try:
        live = admin_client.get_feature_state(environment, feature_state_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not read feature state {feature_state_id} in {environment}: {exc}",
        ) from exc

    feat = live.get("feature") or {}
    flag_name = feat.get("name") if isinstance(feat, dict) else str(live.get("feature_name") or f"feat_{feature_state_id}")

    before = {
        "id": live["id"],
        "enabled": bool(live.get("enabled", False)),
        "feature_state_value": live.get("feature_state_value"),
    }
    after = {
        "id": feature_state_id,
        "enabled": enabled,
        "feature_state_value": feature_state_value,
    }

    diff_dict = {
        "feature_state_id": feature_state_id,
        "environment": environment,
        "flag_name": flag_name,
        "before": before,
        "after": after,
    }
    diff_hash = compute_diff_hash(diff_dict)
    diff_id = f"act_{uuid.uuid4().hex[:12]}"

    now_ts = datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO action_requests (id, diff_hash, feature_state_id, environment, flag_name, before_state, after_state, reason, created_at, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'previewed')
                """,
                (
                    diff_id,
                    diff_hash,
                    feature_state_id,
                    environment,
                    flag_name,
                    _canonical_json(before),
                    _canonical_json(after),
                    reason,
                    now_ts,
                ),
            )
    finally:
        conn.close()

    safe, mig_msg = is_flag_migration_safe(flag_name, enabled)
    migration_check = {
        "blocked": not safe,
        "message": mig_msg,
    }

    return {
        "diff_id": diff_id,
        "action_id": diff_id,
        "diff_hash": diff_hash,
        "feature_state_id": feature_state_id,
        "environment": environment,
        "flag_name": flag_name,
        "before": before,
        "after": after,
        "reason": reason,
        "created_at": now_ts,
        "migration_check": migration_check,
    }


def approve_action(diff_id: str, diff_hash: str, username: str) -> dict[str, Any]:
    """Bind authenticated approval to the exact diff hash."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM action_requests WHERE id = ?", (diff_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Action diff_id not found")

        stored_hash = row["diff_hash"]
        if diff_hash != stored_hash:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Diff hash mismatch: received {diff_hash} != stored {stored_hash}",
            )

        now_ts = datetime.now(timezone.utc).isoformat()
        with conn:
            conn.execute(
                """
                UPDATE action_requests
                SET approved_by = ?, approved_at = ?, status = 'approved'
                WHERE id = ?
                """,
                (username, now_ts, diff_id),
            )
        return {
            "diff_id": diff_id,
            "action_id": diff_id,
            "diff_hash": diff_hash,
            "approved": True,
            "approved_by": username,
            "approved_at": now_ts,
        }
    finally:
        conn.close()


def apply_action(diff_id: str, diff_hash: str, username: str) -> dict[str, Any]:
    """Execute pre-check, apply change to Flagsmith, verify live state, and log to ledger."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM action_requests WHERE id = ?", (diff_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Action diff_id not found")

        if row["status"] != "approved":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Action {diff_id} must be approved prior to apply (current status: {row['status']})",
            )

        if diff_hash != row["diff_hash"]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Diff hash mismatch on apply: {diff_hash} != {row['diff_hash']}",
            )

        env = row["environment"]
        fs_id = row["feature_state_id"]
        flag_name = row["flag_name"]
        before_state = json.loads(row["before_state"])
        after_state = json.loads(row["after_state"])

        # 1. Drift Check: verify live state has not mutated out-of-band
        try:
            live = admin_client.get_feature_state(env, fs_id)
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Live check failed: {exc}") from exc

        live_enabled = bool(live.get("enabled", False))
        live_val = live.get("feature_state_value")
        if live_enabled != before_state["enabled"] or str(live_val or "") != str(before_state.get("feature_state_value") or ""):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Live Flagsmith state drifted since preview. Live: enabled={live_enabled}, value={live_val}. Expected before: {before_state}",
            )

        # 2. Migration Gatekeeper check
        safe, msg = is_flag_migration_safe(flag_name, after_state["enabled"])
        if not safe:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=msg)

        # 3. Apply change
        admin_client.patch_feature_state(
            env_api_key=env,
            feature_state_id=fs_id,
            enabled=after_state["enabled"],
            feature_state_value=after_state.get("feature_state_value"),
        )

        # 4. Immediate verification
        verified_live = admin_client.get_feature_state(env, fs_id)
        assert bool(verified_live["enabled"]) == after_state["enabled"]

        # 5. Log to ledger
        now_ts = datetime.now(timezone.utc).isoformat()
        append_ledger_entry(
            event_type="ACTION_APPLIED",
            actor=username,
            environment=env,
            flag_name=flag_name,
            details={
                "action_id": diff_id,
                "diff_hash": diff_hash,
                "before": before_state,
                "after": after_state,
                "reason": row["reason"],
            },
            timestamp=now_ts,
        )

        with conn:
            conn.execute(
                """
                UPDATE action_requests
                SET applied_at = ?, status = 'applied'
                WHERE id = ?
                """,
                (now_ts, diff_id),
            )

        return {
            "action_id": diff_id,
            "diff_id": diff_id,
            "undo_token": diff_id,
            "status": "applied",
            "verified": True,
            "before": before_state,
            "after": after_state,
            "applied_at": now_ts,
        }
    finally:
        conn.close()


def undo_action(action_id: str, username: str) -> dict[str, Any]:
    """Revert an applied action in Flagsmith and record to ledger."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM action_requests WHERE id = ?", (action_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Action ID '{action_id}' not found")

        if row["status"] != "applied":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Action '{action_id}' cannot be undone because status is '{row['status']}'",
            )

        env = row["environment"]
        fs_id = row["feature_state_id"]
        flag_name = row["flag_name"]
        before_state = json.loads(row["before_state"])

        # Revert in Flagsmith
        admin_client.patch_feature_state(
            env_api_key=env,
            feature_state_id=fs_id,
            enabled=before_state["enabled"],
            feature_state_value=before_state.get("feature_state_value"),
        )

        now_ts = datetime.now(timezone.utc).isoformat()
        append_ledger_entry(
            event_type="ACTION_UNDONE",
            actor=username,
            environment=env,
            flag_name=flag_name,
            details={"action_id": action_id, "reverted_to": before_state},
            timestamp=now_ts,
        )

        with conn:
            conn.execute(
                """
                UPDATE action_requests
                SET undone_at = ?, status = 'undone'
                WHERE id = ?
                """,
                (now_ts, action_id),
            )

        return {
            "action_id": action_id,
            "status": "undone",
            "reverted_to": before_state,
            "undone_at": now_ts,
        }
    finally:
        conn.close()
