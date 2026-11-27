# FlagAtlas Build & Verification Progress

## Milestone Summary

| Milestone | Scope | Status | Verification |
|---|---|---|---|
| **M1** | Security Blockers & Core Hardening (`auth`, `ledger`, `actions`, `policy`, `collector`, `sandbox`, flag consistency) | **COMPLETE** | `12/12` backend security & tamper tests passing + `20/20` `demo-shop` tests passing + clean local commit |
| **M2** | Real Data Derivation & AI Service Hardening (`flow`, `attack_surface`, `constellation`, `access_graph`, `targeting`, `risk`, `incidents`, `gatekeeper`, `scanner`, `ai`) | **IN PROGRESS** | AST code parsing, mtime cache, BM25 indexing, Ollama config, migration table checks |
| **M3** | Complete React Frontend (`frontend/` Vite + TypeScript + Tailwind, P0/P1/P2 views, Action Drawer) | **PLANNED** | Vite build + component unit tests + Playwright UI tests |
| **M4** | Packaging, Dockerfiles, Native Scripts & Final Documentation | **PLANNED** | Dockerfiles, `start_local.sh`, `README.md`, `docs/FEATURE_STATUS.md`, `docs/DEMO_SCRIPT.md` |

---

## M1 Deliverables Completed (Commit `da4ca70`)

1. **B1: Security Holes in Auth Remediated:**
   - Removed all backdoor credentials (`admin123`, `FlagAtlasDashDemoPass123!`, `valid_users={..., "admin"}`) from `backend/app/routers/auth.py`.
   - Admin password stored and compared using bcrypt hash (`FLAGATLAS_ADMIN_PASSWORD_HASH`) via constant-time comparison.
   - Added `scripts/make_admin_hash.py` helper for operator password hashing.
   - Removed insecure default placeholder JWT secret and admin passwords from `Settings`. Startup fails with a clear `ValueError` in production if placeholders or empty secrets are configured (with an explicit `FLAGATLAS_ENV=dev` override that generates a random per-run 256-bit secret).
   - Set JWT token as an `HttpOnly`, `SameSite=Lax` cookie while maintaining Bearer token response compatibility.
   - Added in-memory client IP rate limiter (5 failed attempts / minute per IP) returning `HTTP 429 Too Many Requests`.
   - Fixed `get_current_user` return type annotation to `str`.
   - Created `backend/tests/test_auth_security.py` (7 tests: backdoor rejection, arbitrary usernames rejection, HttpOnly cookie generation, rate-limit enforcement, missing secret startup failure).

2. **B3: Flag-Name Mismatch Resolved:**
   - Replaced all 13 occurrences of nonexistent `new_checkout_pipeline` with canonical `new_checkout_flow` across routers (`attack_surface.py`, `constellation.py`, `flags.py`, `flow.py`, `preview.py`, `ai/service.py`).
   - Added `unapplied_db_schema_gate` to `scripts/seed.py` for the Migration Gatekeeper demo.
   - Created `backend/tests/test_flag_name_consistency.py` (3 tests: canonical flag inventory check, policy YAML reference validation, and zero obsolete flag names).

3. **B4: Policy Live Auto-Revert & Violation Persistence:**
   - Wired `forbid_enabled_in_env` auto-revert directly through the Action Service using system actor `policy:<rule_id>`: generates preview, auto-approves, applies via Action Service with drift check, verifies live Flagsmith state, and writes `POLICY_AUTO_REVERT` ledger entry.
   - Set `auto_reverted=True` only after verified Flagsmith write succeeds; on failure, sets `auto_revert_failed=True` with error details.
   - Added `policy_violations` table to `backend/app/db/session.py` and persistent tracking in `backend/app/policy/engine.py` (records `first_seen`, `last_seen`, `resolved_at`, and `status`).
   - Added generic invalid-state rules and approval-required enforcement for `payments`-tagged flags.
   - Integrated automatic policy evaluation after every collector sync and webhook ingestion.

4. **B5: Timeline Query Ordering & SQL Pagination:**
   - Updated `backend/app/routers/timeline.py` to query `ORDER BY seq DESC LIMIT ?` and reverse results to chronological order (seq ascending) for timeline playback.
   - Added SQL-level environment filtering.
   - Added `before_seq` and `after_seq` query parameters for server-side ledger pagination.

5. **Section 5: Ledger, Actions, Collector & Sandbox Hardening:**
   - **Ledger (`db/ledger.py`):** Updated `compute_entry_hash` to bind ALL columns (`version, seq, prev_hash, timestamp, event_type, actor, flag_name, environment, details_str`) into the cryptographic SHA-256 digest. Added `BEGIN IMMEDIATE` transaction locking to prevent chain forking under concurrency. Added `backend/tests/test_ledger_security.py` verifying that tampering with any column is immediately detected.
   - **Action Service (`actions/service.py`):** Replaced `assert` with explicit verification raising `HTTPException(500, detail="APPLY_VERIFY_FAILED")` and logging `APPLY_VERIFY_FAILED` to ledger. Added drift check to `undo_action`. Added preview TTL (900s) and status checks. Enforced non-policy approver != system actor. Added partial failure compensation handling.
   - **Webhook & Collector (`routers/collector.py`, `collector/collector.py`):** Implemented dual HMAC verification (raw request bytes first, then canonical JSON). Added SHA-256 payload digest replay protection. Configurable `settings.flagsmith_project_id`. Added deletion handling recording `FLAG_REMOVED` in ledger.
   - **Sandbox (`sandbox/runner.py`):** Disabled redirect following via custom `NoRedirectHandler`. Bounded request counts and execution timeouts. Ensured flag restoration via Action Service in `finally`.
