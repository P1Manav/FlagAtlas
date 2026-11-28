"""FlagAtlas Demo Reset Utility.

Restores the baseline demo state across all seeded DemoShop flags via FlagAtlas Action Service,
clears transient incidents, policy violations, and loop-guard history, and records a
cryptographic DEMO_RESET block in the ledger without breaking chain integrity.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "backend"))

from app.actions.service import patch_feature_state
from app.collector.client import FlagsmithAdminClient
from app.collector.collector import sync_flagsmith_state
from app.db.ledger import append_ledger_entry, verify_ledger_chain
from app.db.session import get_connection
from scripts.seed import DEMOSHOP_FLAGS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("reset_demo")


def reset_demo_state() -> int:
    logger.info("Starting FlagAtlas Demo Reset...")
    now_iso = datetime.now(timezone.utc).isoformat()
    spec_by_name = {spec["name"]: spec for spec in DEMOSHOP_FLAGS}

    # 1. Clear transient incidents, policy violations, and loop-guard history
    conn = get_connection()
    try:
        cur = conn.cursor()
        logger.info("Clearing transient incident, violation, and loop-guard records...")
        cur.execute("DELETE FROM incidents")
        cur.execute("DELETE FROM policy_violations")
        cur.execute("DELETE FROM policy_revert_history")

        logger.info("Resetting flag_snapshots to baseline seeded states...")
        for spec in DEMOSHOP_FLAGS:
            name = spec["name"]
            states = {
                env_name: {
                    "enabled": bool(spec["envs"].get(env_name, False)),
                    "feature_state_value": spec["initial_value"],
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

    # Remove any tamper copy created by Scenario 8
    tamper_copy = BASE_DIR / ".runtime" / "flagatlas_tamper_copy.db"
    if tamper_copy.exists():
        tamper_copy.unlink(missing_ok=True)

    # 2. Restore live Flagsmith feature states via Action Service exclusive write path
    restored_count = 0
    try:
        admin_client = FlagsmithAdminClient()
        projects = admin_client.get_projects()
        target_proj = next((p for p in projects if "demoshop" in p["name"].lower()), None)
        if target_proj:
            proj_id = int(target_proj["id"])
            envs = admin_client.get_environments(proj_id)
            env_map = {e["name"].lower(): e["api_key"] for e in envs}
            feat_id_to_name = {
                int(f["id"]): f["name"]
                for f in admin_client.get_features(proj_id)
                if "id" in f and "name" in f
            }
            for env_name in ("development", "staging", "production"):
                env_key = env_map.get(env_name)
                if not env_key:
                    continue
                states = admin_client.get_env_feature_states(env_key)
                for st in states:
                    feat = st.get("feature")
                    if isinstance(feat, dict):
                        fname = feat.get("name")
                    elif st.get("feature_name"):
                        fname = st.get("feature_name")
                    elif isinstance(feat, int):
                        fname = feat_id_to_name.get(feat)
                    else:
                        fname = None
                    if fname in spec_by_name:
                        spec = spec_by_name[fname]
                        desired_enabled = bool(spec["envs"].get(env_name, False))
                        desired_val = spec["initial_value"]
                        curr_enabled = bool(st.get("enabled", False))
                        curr_val = st.get("feature_state_value")
                        if curr_enabled != desired_enabled or str(curr_val or "") != str(desired_val or ""):
                            patch_feature_state(
                                env_key,
                                int(st["id"]),
                                enabled=desired_enabled,
                                feature_state_value=desired_val,
                            )
                            restored_count += 1
                            logger.info(
                                f"Restored {fname} in {env_name}: enabled={desired_enabled}, value={desired_val!r}"
                            )
            # Clean up any scenario-created temporary segment & restore experiment description
            try:
                import httpx
                with httpx.Client(base_url=admin_client.base_url, timeout=5.0) as client:
                    segs = admin_client.get_segments(proj_id)
                    for seg in segs:
                        if seg.get("name") == "sensitive_salary_medical_probe":
                            client.delete(
                                f"/api/v1/projects/{proj_id}/segments/{seg['id']}/",
                                headers=admin_client._headers(),
                            )
                    # Restore checkout_banner_experiment description if modified by Scenario 9
                    features = admin_client.get_features(proj_id)
                    exp_feat = next((f for f in features if f.get("name") == "checkout_banner_experiment"), None)
                    baseline_desc = "Multivariate banner experiment on storefront and products page."
                    if exp_feat and exp_feat.get("description") != baseline_desc:
                        client.patch(
                            f"/api/v1/projects/{proj_id}/features/{exp_feat['id']}/",
                            headers=admin_client._headers(),
                            json={"description": baseline_desc},
                        )
            except Exception as seg_exc:
                logger.warning(f"Segment/feature cleanup skipped: {seg_exc}")

            # Resync snapshots cleanly
            try:
                sync_flagsmith_state(actor="system:demo_reset")
            except Exception as sync_exc:
                logger.warning(f"Post-reset sync skipped: {sync_exc}")
    except Exception as exc:
        logger.warning(f"Live Flagsmith restore skipped or partially applied: {exc}")

    # 3. Append cryptographic DEMO_RESET block to ledger
    logger.info("Appending cryptographic DEMO_RESET block to hash-chained ledger...")
    reset_entry = append_ledger_entry(
        event_type="DEMO_RESET",
        actor="system:demo_reset",
        flag_name=None,
        environment="all",
        details={
            "description": "Demo environment baseline restored",
            "flags_reset_count": len(DEMOSHOP_FLAGS),
            "live_restored_count": restored_count,
            "timestamp": now_iso,
        },
    )
    logger.info(f"DEMO_RESET block created: seq={reset_entry['seq']}, hash={reset_entry['entry_hash'][:16]}...")

    # 4. Mathematically verify ledger chain integrity
    verify_res = verify_ledger_chain()
    if not verify_res.get("valid", False):
        logger.error(f"Ledger verification failed after reset: {verify_res.get('error')}")
        return 1

    logger.info(f"Ledger chain mathematically verified: {verify_res.get('count', 0)} blocks intact, valid=True.")
    return 0


if __name__ == "__main__":
    sys.exit(reset_demo_state())
