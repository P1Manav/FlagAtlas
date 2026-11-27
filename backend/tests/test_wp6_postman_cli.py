"""Unit tests for Flag Postman CLI (scripts/flag_postman.py).

Verifies:
1. Target rejection (non-localhost) exits with code 1.
2. Authentication failure (401/403) exits with code 2.
3. Backend error (500/connection) exits with code 3.
4. Differences detected between ON vs OFF exits with code 4.
5. Identical responses (zero differences) exits with code 0.
6. JSON mode emits valid machine-readable JSON diff.
7. Repeatable --flag probes multiple flags.
"""

from __future__ import annotations

import io
import json
import urllib.error
from unittest.mock import MagicMock, patch

import pytest
import sys
from pathlib import Path

# Add scripts directory to sys.path
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import flag_postman


def _make_mock_response(status_code: int, data: dict | None = None, raw_bytes: bytes | None = None) -> MagicMock:
    m = MagicMock()
    m.status = status_code
    if raw_bytes is not None:
        m.read.return_value = raw_bytes
    elif data is not None:
        m.read.return_value = json.dumps(data).encode("utf-8")
    else:
        m.read.return_value = b""
    m.__enter__.return_value = m
    return m


def test_postman_cli_rejects_non_localhost(capsys: pytest.CaptureFixture) -> None:
    """Exit code 1 when target URL is not localhost."""
    code = flag_postman.main(["-t", "https://example.com", "-e", "/api"])
    assert code == 1
    captured = capsys.readouterr()
    assert "rejected" in captured.err.lower()
    assert "localhost" in captured.err.lower()


def test_postman_cli_auth_failure_exits_2(capsys: pytest.CaptureFixture) -> None:
    """Exit code 2 when login returns 401."""
    http_err = urllib.error.HTTPError(
        url="http://127.0.0.1:8100/api/auth/login",
        code=401,
        msg="Unauthorized",
        hdrs={},
        fp=io.BytesIO(b'{"detail":"Invalid credentials"}'),
    )
    with patch("urllib.request.urlopen", side_effect=http_err):
        code = flag_postman.main(["-t", "http://127.0.0.1:8200", "-e", "/products", "--password", "wrongpass"])
    assert code == 2
    captured = capsys.readouterr()
    assert "Authentication failed" in captured.err


def test_postman_cli_backend_error_exits_3(capsys: pytest.CaptureFixture) -> None:
    """Exit code 3 when backend returns 500 error during diff run."""
    http_err = urllib.error.HTTPError(
        url="http://127.0.0.1:8100/api/sandbox/postman",
        code=500,
        msg="Internal Server Error",
        hdrs={},
        fp=io.BytesIO(b'{"detail":"Flagsmith service unreachable"}'),
    )

    with patch("urllib.request.urlopen", side_effect=http_err):
        code = flag_postman.main(["-t", "http://127.0.0.1:8200", "-e", "/products", "--token", "test_tok"])
    assert code == 3
    captured = capsys.readouterr()
    assert "Backend sandbox error" in captured.err


def test_postman_cli_differences_detected_exits_4(capsys: pytest.CaptureFixture) -> None:
    """Exit code 4 when flag ON vs OFF produces response differences."""
    mock_diff_result = {
        "target_url": "http://127.0.0.1:8200",
        "endpoint": "/products",
        "flag_name": "products_list_enabled",
        "environment": "development",
        "baseline_state": {
            "enabled": True,
            "status_code": 200,
            "latency_ms": 12.5,
            "body_hash": "a1b2c3d4e5f6",
            "headers": {"content-type": "application/json"},
            "body_preview": '{"items": [1, 2, 3]}',
        },
        "toggled_state": {
            "enabled": False,
            "status_code": 403,
            "latency_ms": 8.1,
            "body_hash": "f6e5d4c3b2a1",
            "headers": {"content-type": "application/json"},
            "body_preview": '{"error": "Catalog disabled"}',
        },
        "diff_detected": True,
        "json_diff": {
            "is_json": True,
            "changed_keys": [],
            "added_keys": ["error"],
            "removed_keys": ["items"],
        },
        "header_diff": {"changed_headers": [], "added_headers": [], "removed_headers": []},
        "restored": True,
        "ledger_entry_ids": [101, 102],
    }

    mock_resp = _make_mock_response(200, data=mock_diff_result)

    with patch("urllib.request.urlopen", return_value=mock_resp):
        code = flag_postman.main([
            "-t", "http://127.0.0.1:8200",
            "-e", "/products",
            "-f", "products_list_enabled",
            "--token", "valid_test_token",
        ])

    assert code == 4
    captured = capsys.readouterr()
    assert "DIFFERENCES DETECTED" in captured.out
    assert "HTTP Status:  Baseline (ENABLED): 200  <--->  Toggled (DISABLED): 403" in captured.out
    assert "Ledger Entry IDs: #101, #102" in captured.out
    assert "JSON Body Added Keys:   ['error']" in captured.out
    assert "JSON Body Removed Keys: ['items']" in captured.out


def test_postman_cli_identical_responses_exits_0(capsys: pytest.CaptureFixture) -> None:
    """Exit code 0 when flag ON vs OFF produces identical responses."""
    mock_diff_result = {
        "target_url": "http://127.0.0.1:8200",
        "endpoint": "/static_page",
        "flag_name": "unused_flag",
        "environment": "development",
        "baseline_state": {
            "enabled": False,
            "status_code": 200,
            "latency_ms": 10.0,
            "body_hash": "112233445566",
            "headers": {"content-type": "text/html"},
            "body_preview": "<html>ok</html>",
        },
        "toggled_state": {
            "enabled": True,
            "status_code": 200,
            "latency_ms": 10.2,
            "body_hash": "112233445566",
            "headers": {"content-type": "text/html"},
            "body_preview": "<html>ok</html>",
        },
        "diff_detected": False,
        "json_diff": {"is_json": False, "changed_keys": [], "added_keys": [], "removed_keys": []},
        "header_diff": {"changed_headers": [], "added_headers": [], "removed_headers": []},
        "restored": True,
        "ledger_entry_ids": [200, 201],
    }

    mock_resp = _make_mock_response(200, data=mock_diff_result)

    with patch("urllib.request.urlopen", return_value=mock_resp):
        code = flag_postman.main([
            "-t", "http://127.0.0.1:8200",
            "-e", "/static_page",
            "-f", "unused_flag",
            "--token", "valid_test_token",
        ])

    assert code == 0
    captured = capsys.readouterr()
    assert "NO DIFFERENCES (IDENTICAL)" in captured.out
    assert "Ledger Entry IDs: #200, #201" in captured.out


def test_postman_cli_json_mode_and_repeatable_flag(capsys: pytest.CaptureFixture) -> None:
    """--json mode prints valid json and repeatable -f checks multiple flags."""
    mock_res_1 = {
        "flag_name": "flag_one",
        "diff_detected": False,
        "baseline_state": {"status_code": 200},
        "toggled_state": {"status_code": 200},
    }
    mock_res_2 = {
        "flag_name": "flag_two",
        "diff_detected": True,
        "baseline_state": {"status_code": 200},
        "toggled_state": {"status_code": 500},
    }

    resp1 = _make_mock_response(200, data=mock_res_1)
    resp2 = _make_mock_response(200, data=mock_res_2)

    with patch("urllib.request.urlopen", side_effect=[resp1, resp2]):
        code = flag_postman.main([
            "-t", "http://127.0.0.1:8200",
            "-e", "/test",
            "-f", "flag_one",
            "-f", "flag_two",
            "--token", "valid_test_token",
            "--json",
        ])

    # Differences detected on flag_two -> code 4
    assert code == 4
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["target"] == "http://127.0.0.1:8200"
    assert len(payload["results"]) == 2
    assert payload["results"][0]["flag_name"] == "flag_one"
    assert payload["results"][1]["flag_name"] == "flag_two"
