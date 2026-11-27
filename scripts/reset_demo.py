"""FlagAtlas Demo Reset Utility.

Restores the baseline demo state, clears transient incidents and policy violations,
and records a cryptographic DEMO_RESET block in the ledger without breaking chain integrity.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

# Add backend directory to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR / "backend"))

from app.actions.service import patch_feature_state
from app.collector.client import FlagsmithAdminClient
from app.config import settings
from app.db.ledger import append_ledger_entry, verify_ledger_chain
from app.db.session import get_connection
from scripts.seed import DEMOSHOP_FLAGS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("reset_demo")


def reset_demo_state() -> int:
    logger.info("Starting FlagAtlas Demo Reset...")

    conn = get_connection()
    try:
        cur = conn.cursor()

        # 1. Clear open incidents and violations tables (non-ledger state)
        logger.info("Clearing transient incident and violation records...")
        cur.execute("DELETE FROM incidents")
        cur.execute("DELETE FROM policy_violations")

        # 2. Reset flag snapshots to baseline seeded states
        logger.info("Resetting flag_snapshots to baseline seeded states...")
        now_iso = datetime.now(timezone.utc).isoformat()
        for spec in DEMOSHOP_FLAGS:
            name = spec["name"]
            states = {
                env_name: {
                    "enabled": bool(spec["envs"].get(env_name, False)),
                    "value": spec["initial_value"],
                }
                for env_name in ("development", "staging", "production")
            }
            cur.execute(
                """
                UPDATE flag_snapshots
                SET states = ?, updated_at = ?
                WHERE name = ?
                """,
                (json.dumps(states), now_iso, name),
            )
        conn.commit()
    finally:
        conn.close()

    # 3. Attempt live Flagsmith state restore if server is online
    try:
        admin_client = FlagsmithAdminClient()
        projects = admin_client.get_projects()
        target_proj = next((p for p in projects if "demoshop" in p["name"].lower()), None)
        if target_proj:
            envs = admin_client.get_environments(int(target_proj["id"]))
            env_map = {e["name"]: e["api_key"] for e in envs}
            prod_key = env_map.get("production")
            if prod_key:
                logger.info("Restoring Flagsmith production feature states...")
                states = admin_client.get_env_feature_states(prod_key)
                for st in states:
                    feat = st.get("feature") or {}
                    fname = feat.get("name") if isinstance(feat, dict) else st.get("feature_name")
                    # Restore payment_auth_required to enabled: True
                    if fname == "payment_auth_required":
                        fs_id = st["id"]
                        patch_feature_state(prod_key, fs_id, enabled=True, feature_state_value="strict")
                        logger.info("Restored live Flagsmith 'payment_auth_required' -> enabled=True")
    except Exception as exc:
        logger.warning(f"Live Flagsmith restore skipped or partially applied: {exc}")

    # 4. Append cryptographic DEMO_RESET block to ledger
    logger.info("Appending cryptographic DEMO_RESET block to hash-chained ledger...")
    reset_entry = append_ledger_entry(
        event_type="DEMO_RESET",
        actor="system:demo_reset",
        flag_name=None,
        environment="all",
        details={
            "description": "Demo environment baseline restored",
            "flags_reset_count": len(DEMOSHOP_FLAGS),
            "timestamp": now_iso,
        },
    )
    logger.info(f"DEMO_RESET block created: seq={reset_entry['seq']}, hash={reset_entry['entry_hash'][:16]}...")

    # 5. Mathematically verify ledger chain integrity
    logger.info("Verifying cryptographic ledger chain integrity...")
    verify_res = verify_ledger_chain()
    valid = verify_res.get("valid", False)
    checked = verify_res.get("count", 0)
    err = verify_res.get("error")
    if not valid:
        logger.error(f"Ledger verification failed after reset: {err}")
        return 1

    logger.info(f"Ledger chain mathematically verified: {checked} blocks intact, valid={valid}.")
    logger.info("Demo Reset Complete! Baseline restored and audit chain intact.")
    return 0


if __name__ == "__main__":
    sys.exit(reset_demo_state())
