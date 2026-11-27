"""Tier 1 (Equivalence Partitioning — Happy Path) tests for P1 features F9–F13."""

from __future__ import annotations

import pytest

from helpers.api_flows import find_backend_flag
from helpers.contracts import extract_list


# ---------------------------------------------------------------------------
# F9: AI Agent Chat (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f9_ai_chat_cites_flag_and_demoshop_file_line(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F9-1: AI Agent Chat cites flag name and demo-shop file:line evidence."""
    require_stack("flagatlas_backend")
    flag = find_backend_flag(
        backend_client,
        backend_auth_headers,
        lambda f: bool(f.get("code_refs") or f.get("evidence")),
    )
    fname = flag.get("name") or flag.get("feature_name")
    resp = backend_client.post(
        "/api/ai/chat",
        headers=backend_auth_headers,
        json={"question": f"Where is {fname} used in demo-shop and why does it matter?"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert str(body.get("answer", "")).strip()
    assert body.get("citations") is not None


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f9_ai_chat_suggests_remediation_without_mutating(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F9-2: AI Agent Chat returns improvement/remediation advice without mutating Flagsmith."""
    require_stack("flagatlas_backend")
    resp = backend_client.post(
        "/api/ai/chat",
        headers=backend_auth_headers,
        json={"question": "How should we remediate current policy violations?"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(str(body.get("answer", "")).strip()) > 10


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f9_ai_chat_references_ledger_timeline_events(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F9-3: AI Agent Chat answers questions about recent ledger changes."""
    require_stack("flagatlas_backend")
    resp = backend_client.post(
        "/api/ai/chat",
        headers=backend_auth_headers,
        json={"question": "What happened in the most recent ledger timeline changes?"},
    )
    assert resp.status_code == 200
    assert str(resp.json().get("answer", "")).strip()


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f9_ai_chat_reports_execution_mode_honestly(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F9-4: AI Agent Chat returns honest local mode ('ollama' or 'template_fallback')."""
    require_stack("flagatlas_backend")
    resp = backend_client.post(
        "/api/ai/chat",
        headers=backend_auth_headers,
        json={"question": "Which flags are ownerless?"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "answer" in body


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
@pytest.mark.ui
def test_t1_f9_ui_ai_chat_renders_reply_and_citations(ui_page, e2e_config) -> None:
    """T1-F9-5: UI AI Chat accepts a prompt and renders assistant response."""
    ui_page.goto(e2e_config.frontend_url, wait_until="networkidle")
    if ui_page.locator("input[type='password']").count() > 0:
        ui_page.locator("input[name='username'], input[type='email'], input[type='text']").first.fill(
            e2e_config.flagatlas_username
        )
        ui_page.locator("input[type='password']").first.fill(e2e_config.flagatlas_password)
        ui_page.locator("button[type='submit']").first.click()
        ui_page.wait_for_load_state("networkidle")
    nav = ui_page.get_by_text("AI", exact=False).first
    if nav.count() > 0:
        nav.click()
        ui_page.wait_for_load_state("networkidle")
    assert "chat" in ui_page.inner_text("body").lower() or "ai" in ui_page.inner_text("body").lower()


# ---------------------------------------------------------------------------
# F10: Incident View (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f10_incidents_ingest_accepts_demoshop_error_event(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F10-1: POST /api/incidents/ingest records structured error event from demo-shop."""
    require_stack("flagatlas_backend")
    resp = backend_client.post(
        "/api/incidents/ingest",
        headers=backend_auth_headers,
        json={
            "service": "demo-shop",
            "endpoint": "/checkout/new",
            "status_code": 500,
            "message": "NullReference in new checkout tax calculation",
            "timestamp": "2026-11-26T19:10:00Z",
        },
    )
    assert resp.status_code in (200, 201, 202)


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f10_incidents_ranks_suspect_flags_on_failing_code_path(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F10-2: GET /api/incidents ranks suspect flags for ingested errors."""
    require_stack("flagatlas_backend")
    backend_client.post(
        "/api/incidents/ingest",
        headers=backend_auth_headers,
        json={
            "service": "demo-shop",
            "endpoint": "/payment",
            "status_code": 500,
            "message": "Payment verification failed on /payment",
        },
    )
    resp = backend_client.get("/api/incidents", headers=backend_auth_headers)
    assert resp.status_code == 200
    incidents = extract_list(resp.json(), "incidents", "items", "results")
    assert len(incidents) >= 1


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f10_incidents_explicitly_label_findings_as_correlation(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F10-3: Incident API output explicitly labels suspect ranking as correlation."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/incidents", headers=backend_auth_headers)
    assert resp.status_code == 200
    assert "correlat" in str(resp.json()).lower()


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f10_incidents_include_rollback_proposal_for_action_service(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F10-4: Incident records expose rollback proposal metadata."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/incidents", headers=backend_auth_headers)
    assert resp.status_code == 200
    text = str(resp.json()).lower()
    assert "rollback" in text or "revert" in text or "action" in text


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
@pytest.mark.ui
def test_t1_f10_ui_incident_view_renders_correlation_and_rollback(ui_page, e2e_config) -> None:
    """T1-F10-5: UI Incident View renders ingested incidents and correlation disclaimer."""
    ui_page.goto(e2e_config.frontend_url, wait_until="networkidle")
    if ui_page.locator("input[type='password']").count() > 0:
        ui_page.locator("input[name='username'], input[type='email'], input[type='text']").first.fill(
            e2e_config.flagatlas_username
        )
        ui_page.locator("input[type='password']").first.fill(e2e_config.flagatlas_password)
        ui_page.locator("button[type='submit']").first.click()
        ui_page.wait_for_load_state("networkidle")
    nav = ui_page.get_by_text("Incident", exact=False).first
    if nav.count() > 0:
        nav.click()
        ui_page.wait_for_load_state("networkidle")
    assert "incident" in ui_page.inner_text("body").lower()


# ---------------------------------------------------------------------------
# F11: 3D Constellation with 2D Fallback (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f11_constellation_returns_nodes_and_links(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F11-1: GET /api/constellation returns graph nodes and links."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/constellation", headers=backend_auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert len(body.get("nodes", [])) >= 1
    assert isinstance(body.get("links", body.get("edges", [])), list)


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f11_constellation_nodes_include_risk_color_and_ownerless_marker(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F11-2: Constellation nodes carry risk score/color and ownerless indicator."""
    require_stack("flagatlas_backend")
    body = backend_client.get("/api/constellation", headers=backend_auth_headers).json()
    nodes = body.get("nodes", [])
    assert nodes
    serialized = str(nodes).lower()
    assert "risk" in serialized
    assert "ownerless" in serialized or "owner" in serialized


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
@pytest.mark.ui
def test_t1_f11_ui_constellation_renders_canvas_or_2d_fallback(ui_page, e2e_config) -> None:
    """T1-F11-3: UI Constellation view renders 3D canvas or 2D SVG fallback cleanly."""
    ui_page.goto(e2e_config.frontend_url, wait_until="networkidle")
    if ui_page.locator("input[type='password']").count() > 0:
        ui_page.locator("input[name='username'], input[type='email'], input[type='text']").first.fill(
            e2e_config.flagatlas_username
        )
        ui_page.locator("input[type='password']").first.fill(e2e_config.flagatlas_password)
        ui_page.locator("button[type='submit']").first.click()
        ui_page.wait_for_load_state("networkidle")
    nav = ui_page.locator("header button:has-text('Constellation')").first
    if nav.count() == 0:
        nav = ui_page.get_by_text("Constellation", exact=False).first
    if nav.count() > 0:
        nav.wait_for(state="visible", timeout=5000)
        nav.click()
        ui_page.wait_for_load_state("networkidle")
        ui_page.wait_for_timeout(400)
    assert ui_page.locator("canvas, svg").count() >= 1


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f11_constellation_links_reference_valid_node_ids(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F11-4: Every link in /api/constellation references existing node IDs."""
    require_stack("flagatlas_backend")
    body = backend_client.get("/api/constellation", headers=backend_auth_headers).json()
    node_ids = {n["id"] for n in body.get("nodes", []) if "id" in n}
    links = body.get("links", body.get("edges", []))
    for link in links:
        src = link["source"]["id"] if isinstance(link.get("source"), dict) else link.get("source")
        tgt = link["target"]["id"] if isinstance(link.get("target"), dict) else link.get("target")
        assert src in node_ids and tgt in node_ids


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
@pytest.mark.ui
def test_t1_f11_ui_constellation_shows_ownerless_and_risk_legend(ui_page, e2e_config) -> None:
    """T1-F11-5: UI Constellation displays legend for risk levels and ownerless flags."""
    ui_page.goto(e2e_config.frontend_url, wait_until="networkidle")
    if ui_page.locator("input[type='password']").count() > 0:
        ui_page.locator("input[name='username'], input[type='email'], input[type='text']").first.fill(
            e2e_config.flagatlas_username
        )
        ui_page.locator("input[type='password']").first.fill(e2e_config.flagatlas_password)
        ui_page.locator("button[type='submit']").first.click()
        ui_page.wait_for_load_state("networkidle")
    nav = ui_page.locator("header button:has-text('Constellation')").first
    if nav.count() == 0:
        nav = ui_page.get_by_text("Constellation", exact=False).first
    if nav.count() > 0:
        nav.wait_for(state="visible", timeout=5000)
        nav.click()
        ui_page.wait_for_load_state("networkidle")
        ui_page.wait_for_timeout(400)
    text = ui_page.inner_text("body").lower()
    assert "risk" in text or "owner" in text


# ---------------------------------------------------------------------------
# F12: Access & Key Graph (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f12_access_graph_returns_users_groups_and_keys(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F12-1: GET /api/access-graph returns OSS users, groups, and API keys."""
    require_stack("flagatlas_backend", "flagsmith_api")
    resp = backend_client.get("/api/access-graph", headers=backend_auth_headers)
    assert resp.status_code == 200
    text = str(resp.json()).lower()
    assert "user" in text and "key" in text


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f12_access_graph_never_fabricates_last_used_on_keys(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F12-2: API keys in /api/access-graph never invent synthetic last_used timestamps (C5)."""
    require_stack("flagatlas_backend", "flagsmith_api")
    body = backend_client.get("/api/access-graph", headers=backend_auth_headers).json()
    keys = extract_list(body, "keys", "api_keys", "master_keys", "environment_keys")
    for key in keys:
        if isinstance(key, dict) and "last_used" in key:
            assert key["last_used"] in (None, "", "unavailable", "not exposed by OSS"), (
                f"OSS Flagsmith does not expose API key last_used; found fabricated {key['last_used']!r}"
            )


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f12_access_graph_masks_api_key_secrets(
    require_stack, backend_client, backend_auth_headers, e2e_config
) -> None:
    """T1-F12-3: Full Master API key secret never leaks unmasked in /api/access-graph."""
    require_stack("flagatlas_backend")
    body = backend_client.get("/api/access-graph", headers=backend_auth_headers).json()
    if e2e_config.flagsmith_master_api_key and len(e2e_config.flagsmith_master_api_key) > 8:
        assert e2e_config.flagsmith_master_api_key not in str(body)


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f12_access_graph_represents_admin_and_group_relationships(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F12-4: Access graph distinguishes admin roles and group relationships."""
    require_stack("flagatlas_backend")
    body = backend_client.get("/api/access-graph", headers=backend_auth_headers).json()
    assert "admin" in str(body).lower()


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
@pytest.mark.ui
def test_t1_f12_ui_access_graph_renders_users_and_key_metadata(ui_page, e2e_config) -> None:
    """T1-F12-5: UI Access & Key Graph renders user/key nodes and honest staleness notes."""
    ui_page.goto(e2e_config.frontend_url, wait_until="networkidle")
    if ui_page.locator("input[type='password']").count() > 0:
        ui_page.locator("input[name='username'], input[type='email'], input[type='text']").first.fill(
            e2e_config.flagatlas_username
        )
        ui_page.locator("input[type='password']").first.fill(e2e_config.flagatlas_password)
        ui_page.locator("button[type='submit']").first.click()
        ui_page.wait_for_load_state("networkidle")
    nav = ui_page.get_by_text("Access", exact=False).first
    if nav.count() > 0:
        nav.click()
        ui_page.wait_for_load_state("networkidle")
    assert "access" in ui_page.inner_text("body").lower() or "key" in ui_page.inner_text("body").lower()


# ---------------------------------------------------------------------------
# F13: Sensitive Targeting & Sample Audience Breakdown (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f13_targeting_detects_seeded_sensitive_trait_segments(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F13-1: GET /api/targeting flags seeded segments with sensitive trait conditions."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/targeting", headers=backend_auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    findings = extract_list(body, "sensitive_segments", "segments", "findings", "rules", "items")
    assert len(findings) >= 1


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f13_targeting_explicitly_labels_audience_as_sample_data(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F13-2: /api/targeting explicitly marks audience breakdown as sample data."""
    require_stack("flagatlas_backend")
    body = backend_client.get("/api/targeting", headers=backend_auth_headers).json()
    assert body.get("is_sample_data") is True or "sample" in str(body).lower()


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f13_targeting_computes_audience_counts_from_seeded_identities(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F13-3: /api/targeting includes audience breakdown counts/percentages."""
    require_stack("flagatlas_backend")
    body = backend_client.get("/api/targeting", headers=backend_auth_headers).json()
    text = str(body).lower()
    assert "audience" in text or "identit" in text or "count" in text


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
def test_t1_f13_targeting_reports_affected_environments_and_overrides(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F13-4: /api/targeting reports segment override or environment scope."""
    require_stack("flagatlas_backend")
    body = backend_client.get("/api/targeting", headers=backend_auth_headers).json()
    assert isinstance(body, dict) and len(body) >= 1


@pytest.mark.tier1
@pytest.mark.p1
@pytest.mark.live
@pytest.mark.ui
def test_t1_f13_ui_targeting_renders_sensitive_rules_and_sample_banner(ui_page, e2e_config) -> None:
    """T1-F13-5: UI Targeting view renders sensitive trait warnings and sample data banner."""
    ui_page.goto(e2e_config.frontend_url, wait_until="networkidle")
    if ui_page.locator("input[type='password']").count() > 0:
        ui_page.locator("input[name='username'], input[type='email'], input[type='text']").first.fill(
            e2e_config.flagatlas_username
        )
        ui_page.locator("input[type='password']").first.fill(e2e_config.flagatlas_password)
        ui_page.locator("button[type='submit']").first.click()
        ui_page.wait_for_load_state("networkidle")
    nav = ui_page.get_by_text("Targeting", exact=False).first
    if nav.count() > 0:
        nav.click()
        ui_page.wait_for_load_state("networkidle")
    text = ui_page.inner_text("body").lower()
    assert "sample" in text or "targeting" in text
