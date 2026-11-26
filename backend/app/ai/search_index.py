"""Local Search Index for FlagAtlas AI Chat and Query Retrieval."""

from __future__ import annotations

import re
from typing import Any

from app.db.session import get_connection
from app.scanner.code_scanner import get_code_scan


class SearchIndex:
    """In-memory keyword and token search index across flag metadata, code references, and ledger."""

    def __init__(self) -> None:
        self.documents: list[dict[str, Any]] = []

    def refresh(self) -> None:
        """Rebuild documents from current database snapshots and AST code scanner."""
        docs: list[dict[str, Any]] = []
        conn = get_connection()
        try:
            with conn:
                cur = conn.cursor()
                cur.execute("SELECT * FROM flag_snapshots")
                flags = [dict(r) for r in cur.fetchall()]
        except Exception:
            flags = []
        finally:
            conn.close()

        scan = get_code_scan()
        flag_refs = scan.get("flag_refs", {})
        endpoints = scan.get("endpoints", [])

        # Index flags
        for f in flags:
            name = f["name"]
            desc = f.get("description") or ""
            refs = flag_refs.get(name, [])
            docs.append(
                {
                    "type": "flag",
                    "id": f["feature_id"],
                    "name": name,
                    "description": desc,
                    "server_only": bool(f.get("is_server_key_only")),
                    "owners": f.get("owners", "[]"),
                    "tags": f.get("tags", "[]"),
                    "states": f.get("states", "{}"),
                    "code_refs": refs,
                    "search_text": f"{name} {desc} {' '.join(r.get('function', '') + ' ' + str(r.get('route', '')) for r in refs)}".lower(),
                }
            )

        # Index endpoints
        for ep in endpoints:
            docs.append(
                {
                    "type": "endpoint",
                    "path": ep.get("path"),
                    "method": ep.get("method"),
                    "function": ep.get("function"),
                    "file": ep.get("file"),
                    "line": ep.get("line"),
                    "search_text": f"{ep.get('method')} {ep.get('path')} {ep.get('function')} {ep.get('file')}".lower(),
                }
            )

        self.documents = docs

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """Retrieve most relevant documents matching query tokens."""
        if not self.documents:
            self.refresh()

        tokens = re.findall(r"\w+", query.lower())
        if not tokens:
            return []

        scored: list[tuple[float, dict[str, Any]]] = []
        for doc in self.documents:
            score = 0.0
            search_text = doc.get("search_text", "")
            doc_name = doc.get("name", "").lower()
            for t in tokens:
                if len(t) < 2:
                    continue
                if t in doc_name:
                    score += 5.0  # Exact or partial match on flag name
                if t in search_text:
                    score += 1.0
            if score > 0:
                scored.append((score, doc))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [doc for _, doc in scored[:top_k]]


search_index = SearchIndex()
