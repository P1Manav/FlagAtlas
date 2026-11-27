"""Migration Gatekeeper: Validates Flag-to-Database Schema Migration Dependencies."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import yaml

from app.config import WORKSPACE_ROOT

MANIFEST_PATH = WORKSPACE_ROOT / "migrations" / "flag_migrations.yaml"
DEMOSHOP_DB_PATH = WORKSPACE_ROOT / "demo-shop" / "demoshop.db"


def ensure_demoshop_migrations_db() -> None:
    """Ensure demo-shop SQLite DB exists with schema_migrations tracking table."""
    DEMOSHOP_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DEMOSHOP_DB_PATH))
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TEXT NOT NULL
                );
                """
            )
            # Seed 0001 and 0002 as applied; 0003 remains unapplied to simulate pending migration
            conn.execute(
                """
                INSERT OR IGNORE INTO schema_migrations (version, applied_at)
                VALUES
                    ('0001_initial', '2026-11-20T00:00:00Z'),
                    ('0002_order_ledger_v2', '2026-11-25T12:00:00Z');
                """
            )
    finally:
        conn.close()


def get_applied_migrations() -> set[str]:
    """Query schema_migrations table from demo-shop database."""
    ensure_demoshop_migrations_db()
    conn = sqlite3.connect(str(DEMOSHOP_DB_PATH))
    try:
        cur = conn.cursor()
        cur.execute("SELECT version FROM schema_migrations")
        return {r[0] for r in cur.fetchall()}
    finally:
        conn.close()


def load_migration_manifest() -> list[dict[str, Any]]:
    """Load flag-to-migration manifest from YAML."""
    if not MANIFEST_PATH.exists():
        return [
            {
                "flag_name": "order_ledger_v2_migration",
                "migration_id": "0002_order_ledger_v2",
                "description": "Order ledger partitioned table schema v2",
                "required_for_enabled": True,
            },
            {
                "flag_name": "unapplied_db_schema_gate",
                "migration_id": "0003_future_unapplied_table",
                "description": "Future unapplied database schema migration",
                "required_for_enabled": True,
            },
        ]
    data = yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8")) or {}
    return data.get("migrations", [])


def get_migration_statuses() -> list[dict[str, Any]]:
    """Return all flag-to-migration dependencies dynamically checked against demo-shop SQLite DB."""
    manifest = load_migration_manifest()
    applied = get_applied_migrations()

    res = []
    for m in manifest:
        mid = m.get("migration_id", "")
        is_applied = mid in applied
        res.append(
            {
                "flag_name": m.get("flag_name"),
                "migration_id": mid,
                "description": m.get("description", ""),
                "applied": is_applied,
                "required_for_enabled": m.get("required_for_enabled", True),
            }
        )
    return res


def is_flag_migration_safe(flag_name: str, desired_enabled: bool) -> tuple[bool, str]:
    """Check if a flag can safely be enabled without schema mismatch against real schema_migrations table."""
    if not desired_enabled:
        return True, "Disabling flags is always migration-safe."

    statuses = get_migration_statuses()
    for rule in statuses:
        if rule["flag_name"] == flag_name and rule["required_for_enabled"]:
            if not rule["applied"]:
                return (
                    False,
                    f"Blocked by Migration Gatekeeper: Flag '{flag_name}' requires unapplied database migration '{rule['migration_id']}'",
                )
    return True, "All required migrations are applied."
