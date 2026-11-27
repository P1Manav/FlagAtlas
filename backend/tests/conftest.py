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
            # Seed clean multivariate experiment: checkout_button_color (50/50)
            conn.execute(
                """
                INSERT OR REPLACE INTO flag_snapshots
                (feature_id, name, project_id, description, is_server_key_only, owners, tags, states, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    88889,
                    "checkout_button_color",
                    1,
                    "Clean 50/50 multivariate experiment for button styling",
                    0,
                    json.dumps(["frontend-team@flagatlas.example.invalid"]),
                    json.dumps(["experiment", "ui"]),
                    json.dumps({
                        "Production": {
                            "id": 888891,
                            "enabled": True,
                            "feature_state_value": "blue",
                            "multivariate_options": [
                                {"id": 1, "type": "unicode", "string_value": "green", "default_percentage_allocation": 50.0}
                            ],
                            "multivariate_feature_state_values": [
                                {"id": 101, "multivariate_feature_option": 1, "percentage_allocation": 50.0}
                            ],
                        }
                    }),
                    "2026-11-27T00:00:00Z",
                ),
            )
            # Seed broken multivariate experiment: checkout_banner_experiment (80% + secret leak)
            conn.execute(
                """
                INSERT OR REPLACE INTO flag_snapshots
                (feature_id, name, project_id, description, is_server_key_only, owners, tags, states, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    88890,
                    "checkout_banner_experiment",
                    1,
                    "Multivariate banner experiment on storefront and products page with sensitive salary audience targeting.",
                    0,
                    json.dumps(["growth@flagatlas.example.invalid"]),
                    json.dumps(["experiment", "ui", "payment"]),
                    json.dumps({
                        "Production": {
                            "id": 888901,
                            "enabled": True,
                            "feature_state_value": "control_banner",
                            "multivariate_options": [
                                {"id": 2, "type": "unicode", "string_value": "trust_badge_v1", "default_percentage_allocation": 50.0},
                                {"id": 3, "type": "unicode", "string_value": "https://staging-internal.corp.demo-shop.internal/api/v1/auth?token=sk_test_demo12345", "default_percentage_allocation": 30.0},
                            ],
                            "multivariate_feature_state_values": [
                                {"id": 102, "multivariate_feature_option": 2, "percentage_allocation": 50.0},
                                {"id": 103, "multivariate_feature_option": 3, "percentage_allocation": 30.0},
                            ],
                        }
                    }),
                    "2026-10-01T00:00:00Z",
                ),
            )
    finally:
        conn.close()

