"""Tests for WP3: Truth in numbers, scripts hardening, and OLLAMA_MODEL alignment."""

import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from backend.app.config import WORKSPACE_ROOT, settings
from scripts.check_secrets import get_files_to_scan, run_scan


def test_check_secrets_fallback_when_git_unavailable():
    """Verify that get_files_to_scan gracefully falls back to filesystem walk if git fails."""
    with patch("subprocess.run", side_effect=subprocess.CalledProcessError(1, ["git", "ls-files"])):
        files = get_files_to_scan()
        assert len(files) > 0
        # Common files must be discovered
        assert any("README.md" in f for f in files)
        # Ignored paths must not be present
        for f in files:
            assert "node_modules" not in f
            assert ".venv" not in f
            assert ".runtime" not in f
            assert "__pycache__" not in f


def test_ollama_model_alignment():
    """Verify OLLAMA_MODEL default is qwen2.5:7b-instruct-q4_K_M and documents llama3.2:3b fallback."""
    assert settings.ollama_model == "qwen2.5:7b-instruct-q4_K_M"

    env_example = (WORKSPACE_ROOT / ".env.example").read_text(encoding="utf-8")
    assert "OLLAMA_MODEL=qwen2.5:7b-instruct-q4_K_M" in env_example
    assert "llama3.2:3b" in env_example


def test_no_unsupported_superlative_claims():
    """Verify no unsupported superlative claims (e.g. world's first, novel approach) exist in documentation."""
    readme = (WORKSPACE_ROOT / "README.md").read_text(encoding="utf-8").lower()
    assert "world's first" not in readme
    assert "first-ever" not in readme
    assert "first-of-its-kind" not in readme
    assert "novel tool" not in readme
