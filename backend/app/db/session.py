"""FlagAtlas Database Initialization and Session Management."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from app.config import settings

GENESIS_HASH = "0" * 64


def get_db_path() -> Path:
    p = Path(settings.flagatlas_db_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(get_db_path()), timeout=20.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=20000;")
    return conn


SYNTHETIC_DEMO_FLAGS = [
    {
        "feature_id": 101,
        "name": "payment_auth_required",
        "project_id": 1,
        "description": "[Demo Data] Enforces authenticated user session before payment processing on /payment.",
        "is_server_key_only": 1,
        "owners": '["security-team@flagatlas.internal"]',
        "tags": '["security", "payments", "demo"]',
        "states": '{"development": {"id": 1001, "enabled": true, "environment_key": "development"}, "staging": {"id": 1002, "enabled": true, "environment_key": "staging"}, "production": {"id": 1003, "enabled": true, "environment_key": "production"}}',
    },
    {
        "feature_id": 102,
        "name": "legacy_checkout_bypass",
        "project_id": 1,
        "description": "[Demo Data] Legacy bypass flag that skips authentication checks on /checkout/old when enabled.",
        "is_server_key_only": 0,
        "owners": "[]",
        "tags": '["payments", "checkout", "legacy", "demo"]',
        "states": '{"development": {"id": 1004, "enabled": true, "environment_key": "development"}, "staging": {"id": 1005, "enabled": false, "environment_key": "staging"}, "production": {"id": 1006, "enabled": false, "environment_key": "production"}}',
    },
    {
        "feature_id": 103,
        "name": "strict_pricing_tier",
        "project_id": 1,
        "description": "[Demo Data] Restricts wholesale tier pricing strictly to verified enterprise tenant IDs.",
        "is_server_key_only": 1,
        "owners": '["billing-ops@flagatlas.internal"]',
        "tags": '["payments", "security", "demo"]',
        "states": '{"development": {"id": 1007, "enabled": true, "environment_key": "development"}, "staging": {"id": 1008, "enabled": true, "environment_key": "staging"}, "production": {"id": 1009, "enabled": true, "environment_key": "production"}}',
    },
    {
        "feature_id": 104,
        "name": "beta_recommendations",
        "project_id": 1,
        "description": "[Demo Data] Real-time machine-learning product recommendations engine for retail storefront.",
        "is_server_key_only": 0,
        "owners": '["growth-eng@flagatlas.internal"]',
        "tags": '["experiment", "ui", "demo"]',
        "states": '{"development": {"id": 1010, "enabled": true, "environment_key": "development"}, "staging": {"id": 1011, "enabled": true, "environment_key": "staging"}, "production": {"id": 1012, "enabled": false, "environment_key": "production"}}',
    },
    {
        "feature_id": 105,
        "name": "db_schema_v2_migration",
        "project_id": 1,
        "description": "[Demo Data] Migration gatekeeper flag guarding schema partition rollout v2.",
        "is_server_key_only": 1,
        "owners": '["infra-lead@flagatlas.internal"]',
        "tags": '["migration", "ops", "demo"]',
        "states": '{"development": {"id": 1013, "enabled": true, "environment_key": "development"}, "staging": {"id": 1014, "enabled": false, "environment_key": "staging"}, "production": {"id": 1015, "enabled": false, "environment_key": "production"}}',
    },
]


def seed_demo_data_if_empty(conn: sqlite3.Connection) -> None:
    """Pre-populate synthetic demo flag catalog if local database is completely empty (skipped during pytest)."""
    import os
    if os.environ.get("PYTEST_CURRENT_TEST") is not None:
        return
    cur = conn.cursor()
    cur.execute("SELECT count(*) FROM flag_snapshots")
    count = cur.fetchone()[0]
    if count == 0:
        now_ts = "2026-11-28T00:00:00Z"
        for f in SYNTHETIC_DEMO_FLAGS:
            conn.execute(
                """
                INSERT OR IGNORE INTO flag_snapshots (feature_id, name, project_id, description, is_server_key_only, owners, tags, states, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f["feature_id"],
                    f["name"],
                    f["project_id"],
                    f["description"],
                    f["is_server_key_only"],
                    f["owners"],
                    f["tags"],
                    f["states"],
                    now_ts,
                ),
            )


def init_db() -> None:
    """Initialize database schemas and genesis ledger block."""
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ledger (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    version TEXT NOT NULL DEFAULT 'v2',
                    seq INTEGER NOT NULL UNIQUE,
                    timestamp TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    environment TEXT,
                    flag_name TEXT,
                    details TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    entry_hash TEXT NOT NULL UNIQUE
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS flag_snapshots (
                    feature_id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL UNIQUE,
                    project_id INTEGER,
                    description TEXT,
                    is_server_key_only INTEGER DEFAULT 0,
                    owners TEXT,
                    tags TEXT,
                    states TEXT,
                    updated_at TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS action_requests (
                    id TEXT PRIMARY KEY,
                    diff_hash TEXT NOT NULL,
                    feature_state_id INTEGER NOT NULL,
                    environment TEXT NOT NULL,
                    flag_name TEXT NOT NULL,
                    before_state TEXT NOT NULL,
                    after_state TEXT NOT NULL,
                    reason TEXT,
                    created_at TEXT NOT NULL,
                    approved_by TEXT,
                    approved_at TEXT,
                    applied_at TEXT,
                    undone_at TEXT,
                    status TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS incidents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    service TEXT NOT NULL,
                    endpoint TEXT NOT NULL,
                    status_code INTEGER,
                    message TEXT NOT NULL,
                    flag_context TEXT,
                    suspect_flags TEXT,
                    rollback_proposal TEXT
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS policy_revert_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rule_id TEXT NOT NULL,
                    flag_name TEXT NOT NULL,
                    environment TEXT NOT NULL,
                    timestamp REAL NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS policy_violations (
                    id TEXT PRIMARY KEY,
                    rule_id TEXT NOT NULL,
                    rule_name TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    flag_name TEXT NOT NULL,
                    environment TEXT NOT NULL,
                    message TEXT NOT NULL,
                    first_seen TEXT NOT NULL,
                    last_seen TEXT NOT NULL,
                    resolved_at TEXT,
                    status TEXT NOT NULL,
                    auto_revert INTEGER DEFAULT 0,
                    auto_reverted INTEGER DEFAULT 0,
                    loop_guarded INTEGER DEFAULT 0,
                    remediation TEXT
                );
                """
            )
            seed_demo_data_if_empty(conn)
    finally:
        conn.close()
