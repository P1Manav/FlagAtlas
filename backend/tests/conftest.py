import json
import sys
from pathlib import Path
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# If demo-shop's app.py was loaded as 'app', ensure 'app' points to backend/app package
if "app" in sys.modules and not hasattr(sys.modules["app"], "__path__"):
    del sys.modules["app"]

from app.db.session import init_db, get_connection


@pytest.fixture(autouse=True)
def seed_test_schema_gate_flag() -> None:
    """Ensure unapplied_db_schema_gate snapshot exists for offline unit testing."""
    init_db()
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO flag_snapshots
                (feature_id, name, project_id, description, is_server_key_only, owners, tags, states, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    88888,
                    "unapplied_db_schema_gate",
                    1,
                    "Unit test migration gatekeeper flag",
                    1,
                    json.dumps(["admin@flagatlas.example.invalid"]),
                    json.dumps(["migrations", "security"]),
                    json.dumps({
                        "Production": {
                            "id": 888881,
                            "feature_state_id": 888881,
                            "enabled": False,
                            "value": None,
                            "environment_key": "prod_key_test",
                        }
                    }),
                    "2026-11-27T00:00:00Z",
                ),
            )
    finally:
        conn.close()

