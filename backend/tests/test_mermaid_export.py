"""Unit tests for FlagAtlas V6 Mermaid diagram exports and sanitization."""

from __future__ import annotations

import re
import pytest
from fastapi.testclient import TestClient

from app.diagrams.mermaid_export import (
    sanitize_label,
    sanitize_id,
    generate_flow_mermaid,
    generate_attack_surface_mermaid,
    generate_constellation_mermaid,
    get_architecture_mermaid,
)
from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


def test_sanitize_label_strips_injection_and_caps_length():
    """Verify user inputs cannot inject arbitrary Mermaid syntax or HTML tags."""
    evil_input = '<script>alert("XSS")</script>; `rm -rf /` [malicious] {bad} (parens)'
    cleaned = sanitize_label(evil_input)
    assert "<" not in cleaned
    assert ">" not in cleaned
    assert '"' not in cleaned
    assert "`" not in cleaned
    assert ";" not in cleaned
    assert "[" not in cleaned
    assert "]" not in cleaned
    assert "{" not in cleaned
    assert "}" not in cleaned
    assert "(" not in cleaned
    assert ")" not in cleaned

    # Length capping
    super_long = "A" * 100
    capped = sanitize_label(super_long, max_len=30)
    assert len(capped) <= 30
    assert capped.endswith("...")


def test_sanitize_id_produces_safe_alphanumeric_identifier():
    """Verify node IDs are safe for Mermaid graph parsing."""
    assert sanitize_id("/checkout/new") == "checkout_new"
    assert sanitize_id("123-flag-name!") == "node_123_flag_name"
    assert sanitize_id("Normal_ID") == "Normal_ID"


def test_generate_flow_mermaid_output():
    """Verify Flow Routes Mermaid output has subgraphs, classDefs, and node index."""
    res = generate_flow_mermaid(environment="production")
    assert "mermaid" in res
    assert "meta" in res
    assert "node_index" in res

    code = res["mermaid"]
    assert code.startswith("flowchart LR")
    assert "subgraph" in code
    assert "classDef active" in code
    assert "classDef vulnerable" in code
    assert "route_root" in res["node_index"]
    assert res["meta"]["total_nodes"] > 0


def test_generate_attack_surface_mermaid_output():
    """Verify Attack Surface Mermaid output groups flags, files, and endpoints."""
    res = generate_attack_surface_mermaid()
    assert "mermaid" in res
    code = res["mermaid"]
    assert code.startswith("flowchart LR")
    assert "subgraph G_FLAGS" in code
    assert "subgraph G_FILES" in code
    assert "subgraph G_ENDPOINTS" in code
    assert res["meta"]["endpoint_count"] > 0


def test_generate_constellation_mermaid_output():
    """Verify Constellation cluster overview outputs subgraphs for flag groups."""
    res = generate_constellation_mermaid()
    assert "mermaid" in res
    code = res["mermaid"]
    assert code.startswith("flowchart TB")
    assert "classDef" in code
    assert res["meta"]["total_flags"] > 0


def test_get_architecture_mermaid_output():
    """Verify Architecture endpoint returns docs/architecture.mmd content."""
    res = get_architecture_mermaid()
    assert "mermaid" in res
    assert "flowchart" in res["mermaid"]
    assert res["meta"]["lines"] > 10


def test_api_mermaid_endpoints_require_auth(client):
    """Verify all /api/*/mermaid endpoints reject unauthenticated requests."""
    assert client.get("/api/flow/mermaid").status_code == 401
    assert client.get("/api/attack-surface/mermaid").status_code == 401
    assert client.get("/api/constellation/mermaid").status_code == 401
    assert client.get("/api/architecture/mermaid").status_code == 401
