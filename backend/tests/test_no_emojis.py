"""Test that ensures zero forbidden emojis or pictorial symbols exist in source or docs."""

from __future__ import annotations

import os
import re
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]

EMOJI_PATTERN = re.compile(
    r"[\U00010000-\U0010ffff\u2600-\u27bf\u2300-\u23ff\u2b50\ufe0f]"
)

SCAN_EXTENSIONS = (
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".json",
    ".html",
    ".css",
    ".md",
)

EXCLUDE_DIRS = frozenset({
    ".git",
    "node_modules",
    ".venv",
    ".runtime",
    "flagsmith",
    ".pytest_cache",
    "__pycache__",
    "dist",
})


def test_no_forbidden_emojis_in_source_or_docs():
    """Fail if new emojis are introduced into source files or documentation."""
    violations: list[str] = []

    for root, dirs, files in os.walk(ROOT_DIR):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for fname in files:
            if not fname.endswith(SCAN_EXTENSIONS):
                continue
            fpath = Path(root) / fname
            rel_path = fpath.relative_to(ROOT_DIR)

            # Skip the test file itself and check_no_emojis.py
            if str(rel_path).replace("\\", "/").endswith(("test_no_emojis.py", "check_no_emojis.py")):
                continue

            try:
                content = fpath.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue

            for line_no, line in enumerate(content.splitlines(), start=1):
                matches = EMOJI_PATTERN.findall(line)
                if matches:
                    violations.append(f"{rel_path}:{line_no} [{', '.join(matches)}] -> {line[:60]}")

    assert not violations, f"Detected {len(violations)} forbidden emoji(s):\n" + "\n".join(violations[:15])
