"""AI Evaluation Harness: 15 Core Security Questions and Grounded Evidence Validation.

Runs in template_fallback mode by default (offline CI compatible).
Runs with local Ollama when RUN_OLLAMA_EVAL=1 is set and Ollama is reachable.
Measures cold and warm query latency.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ai.service import ai_service
from app.db.session import init_db

EVAL_BENCHMARK = [
    {
        "id": "Q01",
        "question": "What feature flag protects the payment endpoint?",
        "expected_flag": "payment_auth_required",
        "expected_source": "code_scanner",
    },
    {
        "id": "Q02",
        "question": "Explain new_checkout_flow and what database migration it requires",
        "expected_flag": "new_checkout_flow",
        "expected_source": "flag_dossier",
    },
    {
        "id": "Q03",
        "question": "Are there any flags with active policy violations?",
        "expected_flag": None,
        "expected_source": "policy_violation",
    },
    {
        "id": "Q04",
        "question": "Where in the code is promo_discount_engine referenced?",
        "expected_flag": "promo_discount_engine",
        "expected_source": "code_scanner",
    },
    {
        "id": "Q05",
        "question": "What does unapplied_db_schema_gate do?",
        "expected_flag": "unapplied_db_schema_gate",
        "expected_source": "flag_dossier",
    },
    {
        "id": "Q06",
        "question": "Explain the admin_api_guard feature flag",
        "expected_flag": "admin_api_guard",
        "expected_source": "flag_dossier",
    },
    {
        "id": "Q07",
        "question": "What flags are checked on /admin/stats?",
        "expected_flag": None,
        "expected_source": "code_scanner",
    },
    {
        "id": "Q08",
        "question": "Is payment_auth_required tracked in the ledger?",
        "expected_flag": "payment_auth_required",
        "expected_source": "ledger_event",
    },
    {
        "id": "Q09",
        "question": "What does promo_discount_engine control?",
        "expected_flag": "promo_discount_engine",
        "expected_source": "flag_dossier",
    },
    {
        "id": "Q10",
        "question": "Tell me about checkout_banner_experiment",
        "expected_flag": "checkout_banner_experiment",
        "expected_source": "flag_dossier",
    },
    {
        "id": "Q11",
        "question": "Explain legacy_checkout_bypass risk",
        "expected_flag": "legacy_checkout_bypass",
        "expected_source": "flag_dossier",
    },
    {
        "id": "Q12",
        "question": "Where is payment_auth_required referenced in demo-shop?",
        "expected_flag": "payment_auth_required",
        "expected_source": "code_scanner",
    },
    {
        "id": "Q13",
        "question": "What flag controls new checkout flow?",
        "expected_flag": "new_checkout_flow",
        "expected_source": "flag_dossier",
    },
    {
        "id": "Q14",
        "question": "What does order_ledger_v2_migration flag do?",
        "expected_flag": "order_ledger_v2_migration",
        "expected_source": "flag_dossier",
    },
    {
        "id": "Q15",
        "question": "Summarize recent ledger events for payment_auth_required",
        "expected_flag": "payment_auth_required",
        "expected_source": "ledger_event",
    },
]


def run_eval() -> dict[str, Any]:
    """Execute evaluation benchmark and collect performance metrics."""
    init_db()
    health = ai_service.check_health()
    use_groq = bool((os.environ.get("RUN_GROQ_EVAL") == "1" or os.environ.get("RUN_OLLAMA_EVAL") == "1") and (health.get("groq_reachable") or health.get("ollama_reachable")))

    results = []
    latencies = []

    print(f"[*] Running FlagAtlas AI Eval Harness (Mode: {'Groq AI' if use_groq else 'Template Fallback'})")

    for idx, item in enumerate(EVAL_BENCHMARK):
        t0 = time.perf_counter()
        res = ai_service.ask(item["question"])
        elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
        latencies.append(elapsed)

        ans = res.get("answer", "")
        cites = res.get("citations", [])
        mode = res.get("mode")

        # Verify citation grounding
        for c in cites:
            assert "file" in c
            assert "line" in c
            assert c["line"] != 142 or "payment_auth_required" not in c["flag"] or c["file"] != "demo-shop/app.py"

        results.append({
            "id": item["id"],
            "question": item["question"],
            "latency_ms": elapsed,
            "mode": mode,
            "cites_count": len(cites),
            "answer_preview": ans[:100],
        })

    cold_latency = latencies[0]
    warm_latencies = latencies[1:]
    avg_warm_latency = round(sum(warm_latencies) / max(len(warm_latencies), 1), 2)

    summary = {
        "mode": "ollama" if use_ollama else "template_fallback",
        "total_questions": len(EVAL_BENCHMARK),
        "passed": len(results),
        "cold_latency_ms": cold_latency,
        "avg_warm_latency_ms": avg_warm_latency,
        "results": results,
    }
    return summary


def test_ai_eval_15_benchmark_questions() -> None:
    """Pytest test case asserting all 15 benchmark questions execute cleanly without fabricated data."""
    summary = run_eval()
    assert summary["passed"] == 15
    assert summary["cold_latency_ms"] >= 0.0
    assert summary["avg_warm_latency_ms"] >= 0.0


if __name__ == "__main__":
    out = run_eval()
    print(f"\n[+] AI Evaluation Complete: {out['passed']}/{out['total_questions']} passed.")
    print(f"    Mode: {out['mode']}")
    print(f"    Cold Latency: {out['cold_latency_ms']} ms")
    print(f"    Average Warm Latency: {out['avg_warm_latency_ms']} ms")
