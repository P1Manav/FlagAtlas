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
    finally:
        conn.close()
