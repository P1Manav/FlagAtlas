"""Action Service: The Sole Component Authorized to Mutate Flagsmith."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
import httpx

from app.collector.client import FlagsmithAdminClient
from app.db.ledger import append_ledger_entry
from app.db.session import get_connection
from app.migrations_gatekeeper.checker import is_flag_migration_safe

admin_client = FlagsmithAdminClient()


def patch_feature_state(
    env_api_key: str,
    feature_state_id: int,
    enabled: bool,
    feature_state_value: Any = None,
) -> dict[str, Any]:
    """Execute raw Flagsmith featurestate PATCH write. Authorized exclusively in Action Service."""
    with httpx.Client(base_url=admin_client.base_url, timeout=10.0) as client:
        payload: dict[str, Any] = {"enabled": enabled}
        if feature_state_value is not None:
            payload["feature_state_value"] = feature_state_value
        resp = client.patch(
            f"/api/v1/environments/{env_api_key}/featurestates/{feature_state_id}/",
            json=payload,
            headers=admin_client._headers(),
        )
        resp.raise_for_status()
        return resp.json()

PREVIEW_TTL_SECONDS = 900.0  # 15 minutes TTL for previewed action diffs


def _canonical_json(data: Any) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)


def compute_diff_hash(payload: dict[str, Any]) -> str:
    serialized = _canonical_json(payload)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _is_expired(created_at_iso: str) -> bool:
    try:
        created = datetime.fromisoformat(created_at_iso)
        age = (datetime.now(timezone.utc) - created).total_seconds()
        return age > PREVIEW_TTL_SECONDS
    except Exception:
        return False


def preview_action(
    feature_state_id: int,
    environment: str,
    enabled: bool,
    feature_state_value: Any = None,
    reason: str = "",
    actor: str = "system",
) -> dict[str, Any]:
    """Generate preview diff without mutating Flagsmith and log to ledger."""
    try:
        live = admin_client.get_feature_state(environment, feature_state_id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not read feature state {feature_state_id} in {environment}: {exc}",
        ) from exc

    feat = live.get("feature") or {}
    if isinstance(feat, dict) and feat.get("name"):
        flag_name = str(feat["name"])
    elif live.get("feature_name"):
        flag_name = str(live["feature_name"])
    else:
        flag_name = f"feat_{feature_state_id}"
        try:
            fid_int = int(feat) if isinstance(feat, (int, str)) and str(feat).isdigit() else None
            conn_lookup = get_connection()
            try:
                cur_lookup = conn_lookup.cursor()
                if fid_int is not None:
                    cur_lookup.execute("SELECT name FROM flag_snapshots WHERE feature_id = ?", (fid_int,))
                    r_lookup = cur_lookup.fetchone()
                    if r_lookup and r_lookup["name"]:
                        flag_name = str(r_lookup["name"])
            finally:
                conn_lookup.close()
        except Exception:
            pass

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

    # Log ACTION_PREVIEWED to append-only ledger
    append_ledger_entry(
        event_type="ACTION_PREVIEWED",
        actor=actor,
        environment=environment,
        flag_name=flag_name,
        details={
            "action_id": diff_id,
            "diff_hash": diff_hash,
            "before": before,
            "after": after,
            "reason": reason,
        },
        timestamp=now_ts,
    )

    safe, mig_msg = is_flag_migration_safe(flag_name, enabled)
    migration_check = {
        "status": "pass" if safe else "block",
        "blocked": not safe,
        "unapplied_migrations": [] if safe else [mig_msg],
        "message": mig_msg,
    }

    return {
        "diff_id": diff_id,
        "action_id": diff_id,
        "token": diff_id,
        "diff_hash": diff_hash,
        "feature_state_id": feature_state_id,
        "environment": environment,
        "flag_name": flag_name,
        "before": before,
        "after": after,
        "current_state": {"enabled": before["enabled"], "value": before["feature_state_value"]},
        "target_state": {"enabled": after["enabled"], "value": after["feature_state_value"]},
        "diff_summary": f"{flag_name} ({environment}): enabled {before['enabled']} -> {after['enabled']}",
        "expires_in_seconds": int(PREVIEW_TTL_SECONDS),
        "reason": reason,
        "created_at": now_ts,
        "migration_check": migration_check,
    }


def approve_action(diff_id: str, diff_hash: str, username: str) -> dict[str, Any]:
    """Bind authenticated approval to the exact diff hash, checking TTL and status."""
    # Enforce approver != system actor for manual actions
    if username == "system" or (username.startswith("system:") and not username.startswith("policy:")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="System actor cannot approve non-policy action requests. Operator approval required.",
        )

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM action_requests WHERE id = ?", (diff_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Action diff_id not found")

        curr_status = row["status"]
        if curr_status == "applied":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Action diff has already been applied")
        if curr_status == "approved":
            return {
                "diff_id": diff_id,
                "action_id": diff_id,
                "diff_hash": diff_hash,
                "approved": True,
                "approved_by": row["approved_by"] or username,
                "approved_at": row["approved_at"],
            }
        if curr_status != "previewed":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot approve action in status '{curr_status}'",
            )

        if _is_expired(row["created_at"]):
            with conn:
                conn.execute("UPDATE action_requests SET status = 'expired' WHERE id = ?", (diff_id,))
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Action diff {diff_id} has expired (TTL {int(PREVIEW_TTL_SECONDS)}s exceeded). Please generate a new preview.",
            )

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
            append_ledger_entry(
                event_type="ACTION_APPROVED",
                actor=username,
                environment=row["environment"],
                flag_name=row["flag_name"],
                details={
                    "action_id": diff_id,
                    "diff_hash": diff_hash,
                    "approved_by": username,
                },
                timestamp=now_ts,
                existing_conn=conn,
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
    """Execute pre-check, apply change to Flagsmith, verify live state without assert, and log to ledger."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM action_requests WHERE id = ?", (diff_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Action diff_id not found")

        if row["status"] == "applied":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Action {diff_id} has already been applied",
            )

        if row["status"] != "approved":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Action {diff_id} must be approved prior to apply (current status: {row['status']})",
            )

        if _is_expired(row["created_at"]):
            with conn:
                conn.execute("UPDATE action_requests SET status = 'expired' WHERE id = ?", (diff_id,))
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Action diff {diff_id} has expired prior to apply.",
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

        # 3. Apply change to Flagsmith
        patch_ok = False
        try:
            patch_feature_state(
                env_api_key=env,
                feature_state_id=fs_id,
                enabled=after_state["enabled"],
                feature_state_value=after_state.get("feature_state_value"),
            )
            patch_ok = True
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Flagsmith PATCH mutation failed: {exc}",
            ) from exc

        # 4. Immediate verification: explicit check (NOT assert, which can be stripped under python -O)
        verified_live = admin_client.get_feature_state(env, fs_id)
        verified_enabled = bool(verified_live.get("enabled", False))
        if verified_enabled != after_state["enabled"]:
            now_ts = datetime.now(timezone.utc).isoformat()
            append_ledger_entry(
                event_type="APPLY_VERIFY_FAILED",
                actor=username,
                environment=env,
                flag_name=flag_name,
                details={
                    "action_id": diff_id,
                    "expected": after_state,
                    "actual": verified_live,
                    "reason": "Live state mismatch after PATCH execution",
                },
                timestamp=now_ts,
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"APPLY_VERIFY_FAILED: Flagsmith state was patched but live verification failed (expected enabled={after_state['enabled']}, actual={verified_enabled})",
            )

        # 5. Log ACTION_APPLIED to ledger with partial-failure compensation guard
        now_ts = datetime.now(timezone.utc).isoformat()
        ledger_entry: dict[str, Any] = {}
        try:
            with conn:
                conn.execute(
                    """
                    UPDATE action_requests
                    SET applied_at = ?, status = 'applied'
                    WHERE id = ?
                    """,
                    (now_ts, diff_id),
                )
                ledger_entry = append_ledger_entry(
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
                    existing_conn=conn,
                )
        except Exception as exc:
            # Compensating ledger entry on partial database failure
            append_ledger_entry(
                event_type="ACTION_PARTIAL_FAILURE",
                actor=username,
                environment=env,
                flag_name=flag_name,
                details={
                    "action_id": diff_id,
                    "error": str(exc),
                    "note": "Flagsmith was mutated successfully but local DB update encountered error",
                },
                timestamp=now_ts,
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Action applied to Flagsmith but local ledger record encountered partial failure: {exc}",
            ) from exc

        return {
            "action_id": diff_id,
            "diff_id": diff_id,
            "undo_token": diff_id,
            "status": "applied",
            "verified": True,
            "ledger_seq": ledger_entry.get("seq", 0),
            "message": f"Applied and verified {flag_name} in Flagsmith",
            "before": before_state,
            "after": after_state,
            "applied_at": now_ts,
        }
    finally:
        conn.close()


def undo_action(action_id: str, username: str) -> dict[str, Any]:
    """Revert an applied action in Flagsmith after drift verification, and record to ledger."""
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
                detail=f"Action '{action_id}' cannot be undone because current status is '{row['status']}'",
            )

        env = row["environment"]
        fs_id = row["feature_state_id"]
        flag_name = row["flag_name"]
        before_state = json.loads(row["before_state"])
        after_state = json.loads(row["after_state"])

        # Drift Check prior to undo: verify live Flagsmith state still matches the applied state
        live = admin_client.get_feature_state(env, fs_id)
        live_enabled = bool(live.get("enabled", False))
        if live_enabled != after_state["enabled"]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot undo: Flagsmith live state drifted since action was applied. Live enabled={live_enabled}, expected={after_state['enabled']}",
            )

        # Revert in Flagsmith
        patch_feature_state(
            env_api_key=env,
            feature_state_id=fs_id,
            enabled=before_state["enabled"],
            feature_state_value=before_state.get("feature_state_value"),
        )

        # Verify live reverted state without assert
        verified_live = admin_client.get_feature_state(env, fs_id)
        if bool(verified_live.get("enabled", False)) != before_state["enabled"]:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="APPLY_VERIFY_FAILED: Undo verification failed to match target before-state",
            )

        now_ts = datetime.now(timezone.utc).isoformat()
        with conn:
            conn.execute(
                """
                UPDATE action_requests
                SET undone_at = ?, status = 'undone'
                WHERE id = ?
                """,
                (now_ts, action_id),
            )
            append_ledger_entry(
                event_type="ACTION_UNDONE",
                actor=username,
                environment=env,
                flag_name=flag_name,
                details={"action_id": action_id, "reverted_to": before_state},
                timestamp=now_ts,
                existing_conn=conn,
            )

        return {
            "action_id": action_id,
            "status": "undone",
            "reverted_to": before_state,
            "undone_at": now_ts,
        }
    finally:
        conn.close()
