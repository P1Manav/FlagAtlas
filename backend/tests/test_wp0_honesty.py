"""WP0 Honesty and Hygiene Tests.

Verifies:
1. AI service only cites scanned AST references; falls back to 'no code reference found' (never fabricated lines).
2. Incident correlator sets code_ref to None when no AST match exists (never fabricated 'demo-shop/app.py:1').
3. Targeting analyzer returns data_source='none' and empty identities when none are available (never injects synthetic identities).
4. Access graph returns data_source='unavailable' and empty users when Flagsmith API is unreachable (never injects fabricated admin).
5. Setup docs endpoint enforces authentication, allowlist, and path traversal rejection.
"""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.ai.service import ai_service
from app.analyzers.targeting_analyzer import analyze_segment_targeting
from app.config import settings
from app.main import app
from app.routers import access_graph, incidents


@pytest.fixture
def auth_client() -> TestClient:
    client = TestClient(app)
    username = os.environ.get("FLAGATLAS_ADMIN_USERNAME", "admin")
    password = os.environ.get("FLAGATLAS_ADMIN_PASSWORD") or settings.flagatlas_admin_password
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    token = resp.json()["token"]
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


def test_ai_citations_no_fabricated_lines_when_no_scan_match() -> None:
    """When scanner returns no code refs, AI template answers do not fabricate line numbers."""
    # Test case 1: payment flag question with empty flag_refs
    empty_refs: dict[str, list] = {}
    known_flags = {
        "payment_auth_required": {
            "name": "payment_auth_required",
            "description": "Enforces payment authentication token",
        }
    }
    ans, citations, *rest = ai_service._build_template_answer(
        question="How does payment_auth_required work?",
        matches=[],
        flag_refs=empty_refs,
        known_flags=known_flags,
    )
    assert citations == []
    assert "no code reference found" in ans
    assert "142" not in ans
    assert "115" not in ans

    # Test case 2: payment question with genuine scanned refs
    real_refs = {
        "payment_auth_required": [{"file": "demo-shop/routes.py", "line": 42, "function": "pay"}],
        "new_checkout_flow": [{"file": "demo-shop/checkout.py", "line": 88, "function": "chk"}],
    }
    known_two = {
        "payment_auth_required": {"name": "payment_auth_required", "description": "Auth check"},
        "new_checkout_flow": {"name": "new_checkout_flow", "description": "Checkout flow"},
    }
    ans_real, citations_real, *rest = ai_service._build_template_answer(
        question="Tell me about checkout and payment",
        matches=[],
        flag_refs=real_refs,
        known_flags=known_two,
    )
    assert len(citations_real) == 2
    assert citations_real[0] == {"flag": "payment_auth_required", "file": "demo-shop/routes.py", "line": 42}
    assert citations_real[1] == {"flag": "new_checkout_flow", "file": "demo-shop/checkout.py", "line": 88}
    assert "demo-shop/routes.py:42" in ans_real
    assert "demo-shop/checkout.py:88" in ans_real


def test_incident_suspect_flags_set_code_ref_null_when_no_ast_match() -> None:
    """When no AST code match on failing endpoint, suspect flag has code_ref=None, not demo-shop/app.py:1."""
    # Simulate an incident on an unmapped endpoint with temporal change only
    req = incidents.IncidentIngestRequest(
        service="checkout-service",
        endpoint="/api/unmapped_endpoint",
        message="500 Internal Server Error",
        timestamp="2026-11-27T10:05:00Z",
        environment="production",
    )

    with patch.object(incidents, "get_code_scan") as mock_scan:
        # Flag has references on a different endpoint, none on /api/unmapped_endpoint
        mock_scan.return_value = {
            "flag_refs": {
                "some_flag": [{"file": "demo-shop/other.py", "line": 99, "route": "/other", "function": "other_fn"}]
            }
        }
        with patch.object(incidents, "get_connection") as mock_conn:
            mock_cur = MagicMock()
            mock_cur.fetchall.return_value = [
                {
                    "flag_name": "some_flag",
                    "event_type": "FLAG_UPDATED",
                    "timestamp": "2026-11-27T10:00:00Z",
                    "environment": "production",
                    "details": "{}",
                }
            ]
            mock_conn.return_value.cursor.return_value = mock_cur

            result = incidents.ingest_incident(req, current_user="admin")

    assert len(result["suspect_flags"]) == 1
    suspect = result["suspect_flags"][0]
    assert suspect["code_ref"] is None
    assert suspect["file"] is None
    assert suspect["line"] is None
    assert "1" not in str(suspect["line"])


def test_targeting_analyzer_never_injects_synthetic_identities() -> None:
    """When no identities are provided, targeting analyzer returns data_source='none' and empty identities."""
    segments = [
        {
            "id": 1,
            "name": "VIP Segment",
            "rules": [{"conditions": [{"property": "tier", "operator": "EQUAL", "value": "vip"}]}],
        }
    ]
    res = analyze_segment_targeting(segments=segments, identities=[])
    assert res["data_source"] == "none"
    assert res["identities"] == []
    assert res["total_sample_identities"] == 0
    assert res["audience_breakdown"] == []
    assert not any("helen_sensitive" in str(f) for f in res.get("sensitive_segments", []))


def test_access_graph_returns_unavailable_without_synthetic_admin() -> None:
    """When Flagsmith Admin API is unreachable, access graph returns data_source='unavailable' and empty users."""
    with patch.object(access_graph.admin_client, "get_organisation_users", side_effect=Exception("API down")), \
         patch.object(access_graph.admin_client, "get_organisation_groups", side_effect=Exception("API down")), \
         patch.object(access_graph.admin_client, "get_master_api_keys", side_effect=Exception("API down")), \
         patch.object(access_graph.admin_client, "get_projects", side_effect=Exception("API down")):

        res = access_graph.get_access_graph(current_user="admin")

    assert res["data_source"] == "unavailable"
    assert res["users"] == []
    assert "unavailable" in res["message"].lower()


def test_setup_docs_requires_auth_and_blocks_traversal(auth_client: TestClient) -> None:
    """GET /api/setup/docs/{doc_name} requires auth, allows known docs, and rejects directory traversal."""
    unauthed_client = TestClient(app)

    # 1. Unauthenticated request rejected
    resp_unauth = unauthed_client.get("/api/setup/docs/FLAGSMITH_101.md")
    assert resp_unauth.status_code == 401

    # 2. Authenticated request for allowlisted doc succeeds
    resp_auth = auth_client.get("/api/setup/docs/FLAGSMITH_101.md")
    assert resp_auth.status_code == 200
    assert "Flagsmith" in resp_auth.text or len(resp_auth.text) > 50

    # 3. Path traversal rejected with 400
    resp_traversal = auth_client.get("/api/setup/docs/..%2F..%2FREADME.md")
    assert resp_traversal.status_code in (400, 404)

    resp_traversal2 = auth_client.get("/api/setup/docs/../app.py")
    assert resp_traversal2.status_code in (400, 404)

    # 4. Unknown/unlisted doc rejected with 404
    resp_unknown = auth_client.get("/api/setup/docs/SECRET_INTERNAL_PLAN.md")
    assert resp_unknown.status_code == 404
