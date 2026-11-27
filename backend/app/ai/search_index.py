"""Local BM25 Search Index for FlagAtlas AI Chat and Evidence Retrieval."""

from __future__ import annotations

import re
from typing import Any

from rank_bm25 import BM25Okapi

from app.db.session import get_connection
from app.scanner.code_scanner import get_code_scan


def _tokenize(text: str) -> list[str]:
    return [t.lower() for t in re.findall(r"\w+", text) if len(t) >= 2]


class SearchIndex:
    """In-memory BM25 search index across flag metadata, code references, endpoints, and ledger changes."""

    def __init__(self) -> None:
        self.documents: list[dict[str, Any]] = []
        self.bm25: BM25Okapi | None = None
        self.corpus: list[list[str]] = []

    def refresh(self) -> None:
        """Rebuild documents from current database snapshots and AST code scanner, and index via BM25."""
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
            search_str = f"{name} {desc} {' '.join(r.get('function', '') + ' ' + str(r.get('route', '')) for r in refs)}"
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
                    "search_text": search_str.lower(),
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
        self.corpus = [_tokenize(doc["search_text"]) for doc in docs]
        if self.corpus:
            self.bm25 = BM25Okapi(self.corpus)
        else:
            self.bm25 = None

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """Retrieve most relevant documents matching query tokens using BM25 ranking."""
        if not self.documents or not self.bm25:
            self.refresh()

        tokens = _tokenize(query)
        if not tokens or not self.bm25:
            return []

        scores = self.bm25.get_scores(tokens)
        scored_pairs = [(score, doc) for score, doc in zip(scores, self.documents) if score > 0.0]
        scored_pairs.sort(key=lambda x: x[0], reverse=True)

        return [doc for _, doc in scored_pairs[:top_k]]


search_index = SearchIndex()
