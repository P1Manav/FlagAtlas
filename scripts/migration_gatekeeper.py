#!/usr/bin/env python3
"""Migration Gatekeeper CLI: Audits flag dependencies against real demo-shop SQLite schema_migrations."""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

import yaml

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = WORKSPACE_ROOT / "migrations" / "flag_migrations.yaml"
DEMOSHOP_DB_PATH = WORKSPACE_ROOT / "demo-shop" / "demoshop.db"


def ensure_db() -> None:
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
    ensure_db()
    conn = sqlite3.connect(str(DEMOSHOP_DB_PATH))
    try:
        cur = conn.cursor()
        cur.execute("SELECT version FROM schema_migrations")
        return {r[0] for r in cur.fetchall()}
    finally:
        conn.close()


def load_manifest() -> list[dict]:
    if not MANIFEST_PATH.exists():
        return [
            {"flag_name": "order_ledger_v2_migration", "migration_id": "0002_order_ledger_v2", "required_for_enabled": True},
            {"flag_name": "unapplied_db_schema_gate", "migration_id": "0003_future_unapplied_table", "required_for_enabled": True},
        ]
    data = yaml.safe_load(MANIFEST_PATH.read_text(encoding="utf-8")) or {}
    return data.get("migrations", [])


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Migration Gatekeeper CLI: Prevent activating feature flags before DB migrations are applied.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--flag", "-f", help="Check migration readiness for a specific flag")
    parser.add_argument("--applied-only", action="store_true", help="Ignore unapplied migrations")
    args = parser.parse_args()

    print("[*] Auditing flag-to-schema migration dependencies against demo-shop/demoshop.db...")
    applied = get_applied_migrations()
    manifest = load_manifest()
    violations = []

    for item in manifest:
        flag_name = item.get("flag_name")
        mid = item.get("migration_id")
        is_applied = mid in applied

        if args.flag and flag_name != args.flag:
            continue
        if args.applied_only and not is_applied:
            continue

        if item.get("required_for_enabled", True) and not is_applied:
            violations.append({"flag_name": flag_name, "migration_id": mid})

    if violations:
        print(f"[!] BLOCKED: Found {len(violations)} unapplied schema migration(s) required by feature flags:", file=sys.stderr)
        for v in violations:
            print(f"    - Flag '{v['flag_name']}' requires unapplied migration '{v['migration_id']}'", file=sys.stderr)
        return 1

    print("[+] All required migrations are applied. Safe to proceed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
