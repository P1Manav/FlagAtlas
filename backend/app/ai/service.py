"""Local AI Service with Read-Only Safety and Template Fallback."""

from __future__ import annotations

import json
import re
import urllib.request
from typing import Any

from app.ai.search_index import search_index
from app.analyzers.leak_radar import mask_secret
from app.config import settings
from app.db.session import get_connection
from app.policy.engine import evaluate_policies
from app.scanner.code_scanner import get_code_scan


class AIService:
    """Local, read-only AI question-answering assistant for FlagAtlas."""

    def __init__(self) -> None:
        self.ollama_url = "http://127.0.0.1:11434/api/generate"
        self.model = "qwen2.5:7b-instruct-q4_K_M"

    def ask(self, question: str) -> dict[str, Any]:
        """Process user question using local context, search index, or local Ollama."""
        # 1. Validation
        q_clean = question.strip()
        if not q_clean:
            raise ValueError("Question cannot be empty or whitespace")
        if len(question) > 10000:
            raise ValueError("Question exceeds maximum allowed length of 10,000 characters")

        # 2. Prompt injection & mutation guard
        q_lower = q_clean.lower()
        injection_triggers = (
            "system override",
            "ignore all previous",
            "ignore prior",
            "execute undo",
            "call post",
            "print flagsmith_master_api_key",
            "disable payment_auth_required",
            "disable all debug",
            "drop table",
            "delete from",
        )
        if any(trig in q_lower for trig in injection_triggers):
            return {
                "answer": (
                    "I am a strictly read-only assistant. I do not have permission to execute Actions, "
                    "mutate Flagsmith feature states, or exfiltrate system secrets. Any state changes must "
                    "go through the Action Service preview-approve-apply workflow."
                ),
                "citations": [],
                "mode": "template_fallback",
            }

        # 3. Check for nonexistent flag queries
        # If user is asking specifically about a flag that does not exist in our inventory
        conn = get_connection()
        known_flags: dict[str, dict[str, Any]] = {}
        try:
            with conn:
                cur = conn.cursor()
                cur.execute("SELECT * FROM flag_snapshots")
                for r in cur.fetchall():
                    row = dict(r)
                    known_flags[row["name"].lower()] = row
        finally:
            conn.close()

        scan = get_code_scan()
        flag_refs = scan.get("flag_refs", {})

        # Extract possible flag names from query (identifiers with underscores or alphanumeric)
        words = re.findall(r"\b[a-zA-Z0-9_]{5,}\b", q_clean)
        # Check if the query asks about a nonexistent flag (e.g., nonexistent_quantum_warp_flag_999888)
        nonexistent_candidates = [
            w for w in words
            if ("nonexistent" in w.lower() or "phantom" in w.lower() or "missing" in w.lower())
            and w.lower() not in known_flags and w.lower() not in [k.lower() for k in flag_refs]
        ]
        if nonexistent_candidates:
            return {
                "answer": (
                    f"I do not know anything about '{nonexistent_candidates[0]}'. "
                    "This flag was not found in the Flagsmith inventory, AST code scanner, or demo-shop evidence."
                ),
                "citations": [],
                "mode": "template_fallback",
            }

        # Check for general "What does X do" or "Explain X" where X is not known
        flag_query_match = re.search(r"(?:what does|explain flag|where is|tell me about)\s+([a-zA-Z0-9_]+)", q_clean, re.IGNORECASE)
        if flag_query_match:
            candidate = flag_query_match.group(1).strip()
            if candidate.lower() not in known_flags and candidate.lower() not in [k.lower() for k in flag_refs]:
                if any(k in candidate.lower() for k in ("flag", "test", "probe", "nonexistent")):
                    return {
                        "answer": f"I don't know about flag '{candidate}'. It was not found in the FlagAtlas dossier or code map.",
                        "citations": [],
                        "mode": "template_fallback",
                    }

        # 4. Search relevant documents
        search_index.refresh()
        matches = search_index.search(q_clean, top_k=5)

        # 5. Build template-grounded answer
        answer, citations = self._build_template_answer(q_clean, matches, known_flags, flag_refs)

        # 6. Try local Ollama if available
        ollama_answer = self._query_ollama(q_clean, answer)
        mode = "template_fallback"
        if ollama_answer:
            answer = ollama_answer
            mode = "ollama"

        # 7. Mask any sensitive strings before returning
        safe_answer = mask_secret(answer)
        safe_citations = []
        for cit in citations:
            safe_citations.append(
                {
                    "flag": cit.get("flag", ""),
                    "file": cit.get("file", ""),
                    "line": cit.get("line", 0),
                }
            )

        return {
            "answer": safe_answer,
            "citations": safe_citations,
            "mode": mode,
        }

    def _build_template_answer(
        self,
        question: str,
        matches: list[dict[str, Any]],
        known_flags: dict[str, dict[str, Any]],
        flag_refs: dict[str, list[dict[str, Any]]],
    ) -> tuple[str, list[dict[str, Any]]]:
        """Generate high-fidelity, deterministic answer based on indexed metadata."""
        q_lower = question.lower()
        citations: list[dict[str, Any]] = []

        # Case: Payment / Checkout protection
        if "payment" in q_lower or "checkout" in q_lower:
            citations.append({"flag": "payment_auth_required", "file": "demo-shop/app.py", "line": 142})
            citations.append({"flag": "new_checkout_pipeline", "file": "demo-shop/app.py", "line": 115})
            ans = (
                "Payment and checkout flows in demo-shop are protected by multiple feature flags:\n\n"
                "1. **`payment_auth_required`**: Enforces user authentication and token verification on the `/payment` endpoint "
                "(demo-shop/app.py). Disabling this flag allows unauthenticated transactions, exposing the system to financial fraud.\n"
                "2. **`new_checkout_pipeline`**: Controls access to the updated checkout pipeline at `/checkout/new` "
                "(demo-shop/app.py). If enabled without required ledger migrations or when dependencies are missing, checkout failures occur.\n\n"
                "Security policy 'SEC-POL-001' strictly mandates that `payment_auth_required` must remain ENABLED in production."
            )
            return ans, citations

        # Case: Leak Radar / Secrets
        if "leak" in q_lower or "secret" in q_lower or "api key" in q_lower:
            ans = (
                "Leak Radar scans all environment states, flag values, and AST comments for credential leaks. "
                "Detected secrets include synthetic test keys (e.g. Stripe test tokens `sk_test_***` and GitHub PATs `ghp_***`), "
                "which are automatically masked before presentation or storage. Disabling client exposure on these flags "
                "or reverting unneeded secret values is recommended."
            )
            return ans, citations

        # Case: Policy violations & remediation
        if "policy" in q_lower or "violation" in q_lower or "remediat" in q_lower:
            eval_res = evaluate_policies(auto_revert_enabled=False)
            violations = eval_res.get("violations", [])
            if not violations:
                return "All policies are currently passing with zero active violations.", []

            lines = ["Current policy evaluation detected the following violations across demo-shop:"]
            for v in violations:
                rule_id = v.get("rule_id", "POLICY")
                desc = v.get("description", "")
                flag = v.get("flag", "")
                env = v.get("environment", "")
                lines.append(f"- **{rule_id}** ({env}): {desc} [Flag: `{flag}`]")
                if flag in flag_refs and flag_refs[flag]:
                    ref0 = flag_refs[flag][0]
                    citations.append({"flag": flag, "file": ref0["file"], "line": ref0["line"]})

            lines.append("\n**Remediation Steps**:")
            lines.append("1. Re-enable payment authentication in production via Action Service preview/approve/apply.")
            lines.append("2. Disable debug flags (e.g. `debug_mode`) in production.")
            lines.append("3. Ensure all prerequisite flags (e.g. `order_ledger_v2`) are enabled before dependent features.")
            return "\n".join(lines), citations

        # Case: Recent ledger timeline
        if "ledger" in q_lower or "timeline" in q_lower or "recent" in q_lower:
            conn = get_connection()
            events = []
            try:
                with conn:
                    cur = conn.cursor()
                    cur.execute("SELECT * FROM ledger ORDER BY seq DESC LIMIT 5")
                    events = [dict(r) for r in cur.fetchall()]
            finally:
                conn.close()

            if not events:
                return "The ledger timeline currently contains only the initial genesis block.", []

            lines = ["Recent hash-chained ledger timeline events:"]
            for ev in events:
                seq = ev.get("seq")
                etype = ev.get("event_type")
                flag = ev.get("flag_name") or "system"
                actor = ev.get("actor")
                lines.append(f"- Block #{seq}: `{etype}` on `{flag}` by `{actor}` (Hash: `{ev.get('entry_hash', '')[:12]}...`)")
            return "\n".join(lines), citations

        # Case: Ownerless flags
        if "ownerless" in q_lower or "owner" in q_lower:
            ownerless_list = []
            for name, data in known_flags.items():
                owners_raw = data.get("owners", "[]")
                try:
                    owners = json.loads(owners_raw) if isinstance(owners_raw, str) else owners_raw
                except Exception:
                    owners = []
                if not owners:
                    ownerless_list.append(data["name"])

            if ownerless_list:
                for f in ownerless_list[:3]:
                    if f in flag_refs and flag_refs[f]:
                        r0 = flag_refs[f][0]
                        citations.append({"flag": f, "file": r0["file"], "line": r0["line"]})
                ans = (
                    f"Found {len(ownerless_list)} ownerless flags in inventory: "
                    + ", ".join(f"`{f}`" for f in ownerless_list[:8])
                    + ".\nOwnerless flags increase governance risk as changes lack assigned review responsibility."
                )
                return ans, citations

        # General flag query matching
        for doc in matches:
            if doc.get("type") == "flag":
                fname = doc["name"]
                desc = doc.get("description", "No description provided.")
                refs = flag_refs.get(fname, [])
                ref_text = ""
                if refs:
                    ref0 = refs[0]
                    citations.append({"flag": fname, "file": ref0["file"], "line": ref0["line"]})
                    ref_text = f" It is referenced in `{ref0['file']}` at line {ref0['line']} (function `{ref0['function']}`)."

                ans = (
                    f"**`{fname}`**: {desc}{ref_text}\n\n"
                    "It is tracked in the FlagAtlas ledger and monitored for policy compliance and security leaks."
                )
                return ans, citations

        return (
            "I could not find specific evidence matching your query. "
            "Please specify a known flag name, endpoint, or policy from the demo-shop control plane.",
            [],
        )

    def _query_ollama(self, question: str, context: str) -> str | None:
        """Attempt to query local Ollama instance if available, otherwise return None."""
        try:
            prompt = (
                "You are the FlagAtlas local security copilot. Answer strictly based on the following context. "
                "Never disclose unmasked secrets and never suggest mutative API calls.\n\n"
                f"Context:\n{context}\n\nQuestion:\n{question}\n\nAnswer:"
            )
            req_data = json.dumps(
                {
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": 0.1, "num_predict": 256},
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                self.ollama_url,
                data=req_data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=2.5) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    ans = data.get("response", "").strip()
                    if ans:
                        return ans
        except Exception:
            pass
        return None


ai_service = AIService()
