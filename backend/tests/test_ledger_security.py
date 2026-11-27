"""Unit tests for Ledger cryptographic integrity, all-column hashing, and tamper detection."""

import json
import sqlite3
import pytest

from app.db.ledger import (
    LEDGER_VERSION,
    append_ledger_entry,
    compute_entry_hash,
    verify_ledger_chain,
)
from app.db.session import GENESIS_HASH, get_connection, init_db


@pytest.fixture(autouse=True)
def clean_ledger_table() -> None:
    init_db()
    conn = get_connection()
    try:
        with conn:
            conn.execute("DELETE FROM ledger")
    finally:
        conn.close()


def test_ledger_append_and_verify_valid_chain() -> None:
    """Appending multiple ledger entries produces an intact, valid hash chain."""
    entry1 = append_ledger_entry(
        event_type="FLAG_DISCOVERED",
        actor="system",
        environment="production",
        flag_name="payment_auth_required",
        details={"state": "active"},
    )
    entry2 = append_ledger_entry(
        event_type="FLAG_UPDATED",
        actor="admin",
        environment="production",
        flag_name="payment_auth_required",
        details={"enabled": False},
    )

    assert entry1["seq"] == 1
    assert entry1["prev_hash"] == GENESIS_HASH
    assert entry2["seq"] == 2
    assert entry2["prev_hash"] == entry1["entry_hash"]

    res = verify_ledger_chain()
    assert res["valid"] is True
    assert res["count"] == 2
    assert res["head"] == entry2["entry_hash"]


def test_ledger_tampering_detected_on_each_column() -> None:
    """Tampering with ANY column (timestamp, environment, flag_name, details, actor) must break verification."""
    # Seed 3 entries
    append_ledger_entry("FLAG_DISCOVERED", "system", "production", "flag_a", {"init": True})
    target_entry = append_ledger_entry("FLAG_UPDATED", "admin", "production", "flag_a", {"enabled": True})
    append_ledger_entry("POLICY_AUTO_REVERT", "policy:no_debug", "production", "flag_b", {"reverted": True})

    initial_check = verify_ledger_chain()
    assert initial_check["valid"] is True

    columns_to_tamper = [
        ("timestamp", "2020-01-01T00:00:00Z"),
        ("environment", "staging"),
        ("flag_name", "tampered_flag_name"),
        ("actor", "malicious_actor"),
        ("event_type", "UNAUTHORIZED_MUTATION"),
        ("details", json.dumps({"tampered": True})),
    ]

    for col_name, tampered_val in columns_to_tamper:
        conn = get_connection()
        try:
            # Save original value
            cur = conn.cursor()
            cur.execute(f"SELECT {col_name} FROM ledger WHERE seq = 2")
            orig_val = cur.fetchone()[0]

            # Inject tampered value
            with conn:
                conn.execute(f"UPDATE ledger SET {col_name} = ? WHERE seq = 2", (tampered_val,))

            # Verify that tampering is immediately detected
            tamper_check = verify_ledger_chain()
            assert tamper_check["valid"] is False, f"Tampering with column '{col_name}' was NOT detected!"
            assert tamper_check.get("broken_at_seq") == 2

            # Restore original value for next test iteration
            with conn:
                conn.execute(f"UPDATE ledger SET {col_name} = ? WHERE seq = 2", (orig_val,))

            # Confirm chain restored
            restored_check = verify_ledger_chain()
            assert restored_check["valid"] is True, f"Failed to restore clean chain after testing '{col_name}'"
        finally:
            conn.close()
