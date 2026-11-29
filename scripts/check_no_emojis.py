"""Emoji linter for FlagAtlas repository.

Fails if any forbidden Unicode emojis or pictorial symbols are introduced
into source code, UI templates, documentation, or configuration.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

# Emoji regex covering emoji presentation, symbols, pictographs, transportation, flags
EMOJI_PATTERN = re.compile(
    r"[\U00010000-\U0010ffff\u2600-\u27bf\u2300-\u23ff\u2b50\ufe0f]"
)

# Allowed file extensions to scan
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
    ".yaml",
    ".yml",
    ".sh",
    ".ps1",
)

# Directories to skip
EXCLUDE_DIRS = frozenset({
    ".git",
    "node_modules",
    ".venv",
    ".runtime",
    "flagsmith",
    "demo_video",
    ".pytest_cache",
    "__pycache__",
    "dist",
})


def scan_for_emojis() -> int:
    violations: list[tuple[str, int, list[str], str]] = []

    for root, dirs, files in os.walk(ROOT_DIR):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for fname in files:
            if not fname.endswith(SCAN_EXTENSIONS):
                continue
            fpath = Path(root) / fname
            rel_path = fpath.relative_to(ROOT_DIR)

            try:
                content = fpath.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue

            for line_no, line in enumerate(content.splitlines(), start=1):
                # Skip the regex definition inside this checker and inside test_no_emojis.py
                if "EMOJI_PATTERN" in line or "U00010000" in line or "u2600" in line:
                    continue

                matches = EMOJI_PATTERN.findall(line)
                if matches:
                    violations.append((str(rel_path), line_no, matches, line.strip()))

    if violations:
        print(f"[FAIL] Found {len(violations)} emoji violation(s) across repository:")
        for path, line_no, m, line in violations:
            print(f"  {path}:{line_no} [{', '.join(m)}] -> {line[:80]}")
        return 1

    print("[PASS] Scanned repository. Zero forbidden emojis found across all source and documentation files.")
    return 0


if __name__ == "__main__":
    sys.exit(scan_for_emojis())
