# FlagAtlas Build & Verification Progress

## Milestone Summary

| Milestone | Scope | Status | Verification |
|---|---|---|---|
| **M1** | Security Blockers & Core Hardening (`auth`, `ledger`, `actions`, `policy`, `collector`, `sandbox`, flag consistency) | **COMPLETE** (`da4ca70`) | `12/12` backend security & tamper tests passing + `20/20` `demo-shop` tests passing + clean local commit |
| **M2** | Real Data Derivation & AI Service Hardening (`flow`, `attack_surface`, `constellation`, `access_graph`, `targeting`, `risk`, `incidents`, `gatekeeper`, `scanner`, `ai`) | **COMPLETE** (`c35bf97`) | Python `ast` + JS/Jinja regex scanning, mtime cache, BM25 indexing, Ollama config, migration table checks |
| **M3** | Complete React Frontend (`frontend/` Vite + TypeScript + Tailwind, P0/P1/P2 views, Action Drawer) | **COMPLETE** (`74c5e83`) | 15/15 views built, screenshots captured, 17/17 `@pytest.mark.ui` Playwright tests passing |
| **M4** | Packaging, Dockerfiles, Native Scripts & Final Documentation | **COMPLETE** (`087c996`) | Multi-service Dockerfiles, `start_local.sh`, `start_local.ps1`, `LICENSE`, `README.md`, `docs/FEATURE_STATUS.md`, `docs/DEMO_SCRIPT.md`, `docs/DEVPOST.md` |
| **V2** | Review Remediation, Self-Flags Enforcement, Real Logic & Reset Utility | **COMPLETE** (`a21bf42`) | 41/41 backend & demo-shop tests, 17/17 UI tests, 54 offline E2E invariant tests passed / 207 skipped (live daemons not running in V2) |
| **V3** | Flagsmith Visibility, DemoShop SDK Showcase, Scenario Lab, Start Here, 2D/3D Constellation, Live E2E & Demo Flow | **COMPLETE** | `52/52` backend + demo-shop tests (`25` + `27`), `17/17` Playwright UI tests, **`256 passed, 5 skipped, 0 failed`** live E2E (`E2E_REQUIRE_LIVE=1 E2E_REQUIRE_UI=1`) |
| **V4** | Hackathon Control Plane Upgrade: Generic Scanner, Real Flow Routes, Attack Surface Graph with xyflow, Local AI Safety, Unified Incident Replay, Experiment Guard, Postman CLI & Dynamic Probes | **COMPLETE** | `91/91` unit & demo-shop tests (`64` + `27`), `15/15` AI benchmark evals, `54 passed, 207 skipped, 0 failed` offline E2E, clean React 19 build (`tsc -b && vite build`) |
| **V5** | Master Polish, Truth in Numbers, Real Local AI Benchmark, Security Hardening, Refreshed DEMO_FLOW, Full Package | **COMPLETE** | `94/94` unit tests clean DB, `256 passed, 5 skipped` live E2E, `17/17` UI tests, `15/15` Local AI on RTX 3060 Ti (`qwen2.5:7b-instruct-q4_K_M`, 2.6s warm), secrets scan 0 secrets, architecture SVG/PNG, 20s hero GIF |
| **V6** | Production-Grade Visual Upgrade & Cartographer Identity | **COMPLETE** | `103/103` backend unit tests, `21/21` Playwright UI & visual checks, 2996x4344px architecture PNG + SVG, 2.18 MB 20s hero GIF, code-split bundles (126 kB gzip initial, down from 1.27 MB), 4 native Mermaid diagram specs |
| **V7** | Hackathon Truth, Hardening & Evidence Pass (WP1-WP6) | **COMPLETE** | `128/128` backend & demo-shop unit tests (101 backend + 27 demo-shop), 21/21 UI tests (author's workstation), 256/261 live E2E (author's workstation), 15/15 local AI benchmark (author's workstation), 332 tracked files scanned (0 secrets) |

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

---

## M2 Deliverables Completed (Commit `c35bf97`)

1. **AST Code Scanner (`scanner/code_scanner.py`):**
   - Multi-language scanning (Python built-in `ast` parser, clean regex scanners for JS/TS and Jinja templates).
   - In-memory `mtime`-based caching for low latency.
   - Scans all files across `demo-shop/` dynamically, extracting endpoints, HTTP methods, and governing flags.

2. **Real Data Derivations in Routers:**
   - **Flow Routes (`routers/flow.py`):** Dynamic derivation of route nodes and edges from AST scanner; real `vulnerable` state when route is active without its guard flag.
   - **Constellation Map (`routers/constellation.py`):** Force-directed graph (`react-force-graph-2d`); connections derived strictly from shared files, dependency pairs, and policy requirements.
   - **Attack Surface (`routers/attack_surface.py`):** Multi-tier flags -> files -> endpoints graph scanning all application files; live misuse probe detects UI-hidden / API-open flaws.
   - **Access Graph (`routers/access_graph.py`):** Real Flagsmith Admin API queries for users, groups, and keys; honest `null` + `oss_limitation` for unexposed fields (`last_used`).
   - **Targeting & Audience (`analyzers/targeting_analyzer.py`):** Evaluated from synthetic identities and segment rules; sensitive PII trait detection across segment names, descriptions, and rule conditions.
   - **Incident Correlator (`routers/incidents.py`):** Temporal proximity + AST callgraph weights for accurate suspect ranking.
   - **Migration Gatekeeper (`migrations_gatekeeper/checker.py`):** Audits SQLite `schema_migrations` table before permitting flag activation.

3. **Local AI Service Hardening (`ai/service.py`):**
   - In-memory BM25 index over flag metadata, dossier, and AST references.
   - Configurable local Ollama endpoint (`FLAGATLAS_OLLAMA_MODEL`, default `llama3.2:3b` fitting in ~6 GB VRAM).
   - Strict read-only system prompt; returns clickable `file:line` citation badges.
   - Automatic template fallback when Ollama is offline or unavailable.

---

## M3 Deliverables Completed (Frontend & Visual Dashboard)

1. **Vite + React 19 + TypeScript + Tailwind Frontend (`frontend/`):**
   - Responsive layout with Sidebar navigation, environment badge, and status pill.
   - Unified API client (`src/api/client.ts`) with credentials support, error interceptor, and typed models.
   - High-performance visual libraries: `@xyflow/react` for flow routing, `react-force-graph-2d` for constellation topology, Recharts for timeline and incident charts, `lucide-react` icons.

2. **All P0, P1, P2 Dashboards Implemented:**
   - **Login (`Login.tsx`):** Bcrypt credential verification, rate-limit visual feedback.
   - **Inventory (`Inventory.tsx`):** Filterable/sortable table, risk badges, environment toggle switches, slide-out Flag Dossier.
   - **Flag Dossier (`FlagDossier.tsx`):** AST code refs with `file:line`, what it protects, failure mode, effect of absence, leak status, policy violations, and ledger history.
   - **The Action Drawer (`ActionDrawer.tsx`):** Hero 4-step workflow: Preview Diff -> Approve exact `diff_hash` -> Apply with live drift check & verify -> Safe Undo.
   - **Flow Routes (`FlowRoutes.tsx`):** Interactive React Flow canvas with active, blocked, unreachable, and vulnerable states; interactive simulated overrides.
   - **Attack Surface (`AttackSurface.tsx`):** Multi-tier flags -> files -> endpoints graph; live flaw probe highlighting UI-hidden / API-open routes.
   - **Change Timeline (`Timeline.tsx`):** Scrub bar with play/pause controls; **Verify Ledger Chain** hero button validating SHA-256 block digests.
   - **Leak Radar (`LeakRadar.tsx`):** Client vs server key exposure with strictly masked values (`sk_test_***`).
   - **Policy Board (`PolicyBoard.tsx`):** Rule violations with auto-revert / loop-guard badges and "Fix with Action Service" integration.
   - **AI Copilot (`AIChat.tsx`):** Local copilot with clickable `file:line` citations, mode badge (Ollama / Template), and read-only notice.
   - **Incidents View (`Incidents.tsx`):** Error surge correlation with suspect flag ranking and rollback proposal button.
   - **Constellation Map (`Constellation.tsx`):** Force-directed graph with risk coloring, ownerless hollow rings, and click-through to dossier.
   - **Access Graph (`AccessGraph.tsx`):** User roles and API keys with honest OSS limitation callout box.
   - **Targeting & Audience (`Targeting.tsx`):** Audience breakdown and sensitive PII trait radar.
   - **Lab & Gatekeeper (`LabAndGatekeeper.tsx`):** Sandbox misuse simulator, Postman diff, staging preview, and database migration gatekeeper.

3. **Visual Assets & Verification:**
   - Captured 15 high-resolution PNG screenshots into `docs/screenshots/`.
   - **17/17 `@pytest.mark.ui` Playwright tests passing** via `scripts/run_ui_tests.py`.

---

## M4 Deliverables Completed (Packaging, Scripts & Documentation)

1. **Docker Containerization:**
   - `backend/Dockerfile`: Multi-stage Python 3.11-slim container with curl health check.
   - `frontend/Dockerfile`: Multi-stage Node.js build + Nginx Alpine static server.
   - `demo-shop/Dockerfile`: Lightweight Python FastAPI test shop container.
   - Cleaned root `docker-compose.yml` build configurations.

2. **Native Cross-Platform Scripts:**
   - `scripts/start_local.ps1`: Automated Windows setup and launcher (Flagsmith, Postgres, virtualenv, frontend, demo-shop).
   - `scripts/start_local.sh`: Automated Linux/macOS setup and launcher with terminal multiplexing.

3. **Complete Documentation Suite:**
   - `LICENSE`: Apache 2.0 open-source license.
   - `README.md`: High-impact project README with embedded Mermaid architecture diagram, quickstart guides, screenshots gallery, and honest OSS limitations disclosure.
   - `docs/FEATURE_STATUS.md`: Full audit and status matrix of features F1–F16.
   - `docs/DEMO_SCRIPT.md`: Timestamped 3-minute video demo script and 90-second speed-cut version.
   - `docs/DEVPOST.md`: Official hackathon submission document.

---

## V2 Deliverables Completed (Review Remediation & Polish)

1. **C1: Containerization & Dependency Hygiene:**
   - Root build context configured in `docker-compose.yml` (`context: .`, `dockerfile: backend/Dockerfile`), copying `backend/`, `policies/`, `migrations/`, and `demo-shop/`.
   - `WORKSPACE_ROOT` dynamically resolves across container (`/app`) and local paths.
   - Dropped heavy/unused dependencies (`sentence-transformers`, `tree-sitter`) from `requirements.txt`.
   - Added container healthchecks for `flagatlas-backend`, `demo-shop`, and frontend nginx container.
   - Documented host execution status honestly (native PowerShell and bash scripts verified; Docker compose prepared with multi-stage recipes).

2. **C2: Self-Flags Canonical Unification & Router Enforcement:**
   - Unified 10 canonical self-flags in `backend/app/self_flags.py`: `flagatlas_leak_radar`, `flagatlas_policy_engine`, `flagatlas_flow_routes`, `flagatlas_attack_graph`, `flagatlas_ai_chat`, `flagatlas_incidents`, `flagatlas_constellation_3d`, `flagatlas_access_graph`, `flagatlas_targeting_check`, `flagatlas_sandbox_lab`.
   - Backend enforces `require_self_flag(flag_name)` dependency across all 10 module routers, returning `403 Forbidden` if disabled.
   - Frontend `Navbar.tsx` dynamically filters tabs based on live self-flags, automatically falling back to `'inventory'` if an active tab is toggled off.
   - Verified via unit test suite `backend/tests/test_self_flags_and_docker.py` (4/4 passing).

3. **C3: Documentation Alignment & Visual Terminology:**
   - Renamed "3D Constellation" to "Constellation Map" across all frontend views, navigation menus, and documentation to accurately describe the 2D force-directed layout (`react-force-graph-2d`).
   - Corrected DemoShop framework references from Flask to FastAPI across all documentation.
   - Aligned local AI model configuration to `llama3.2:3b` across `.env.example`, `config.py`, `docs/THIRD_PARTY.md`, and `README.md`.
   - Replaced stale analyzer paths in documentation with active paths (`scanner/code_scanner.py`, `routers/incidents.py`, `migrations_gatekeeper/checker.py`).

4. **Section 3: Real Logic Remediation & Architectural Safety:**
   - **Dynamic Dependencies:** Flagsmith API dependencies + YAML policy requirements + labeled fallback dictionary (`KNOWN_DEPENDENCIES_FALLBACK`).
   - **Dynamic Flow Routes:** Routes derived dynamically from scanner; flags absent from inventory map to `status: "unknown"`.
   - **Generic Attack Surface Flaw Discovery:** Live probe scans all guarded/critical endpoints dynamically, detecting UI-hidden / API-open vulnerabilities without hardcoded endpoints.
   - **Honest Access Graph Rules:** Evaluates over-privileged keys and users via explicit rules (dormant `>30d` or `>1 admin`), annotating unexposed fields with `oss_limitation`.
   - **Sole Write Path Invariant:** Relocated Flagsmith `patch_feature_state` exclusively into `backend/app/actions/service.py`, ensuring zero non-action modules mutate Flagsmith.
   - **CSRF Defense:** Added `X-FlagAtlas-CSRF` header enforcement on mutating cookie-authenticated endpoints.
   - **AI Context Capping & Pre-Masking:** Token-capped prompts and pre-masked credentials before local LLM invocation.
   - **Live Lab Preview:** Embedded live `demo-shop` iframe in `LabAndGatekeeper.tsx` with static fallback.

5. **Section 4: Demo Reset Utility:**
   - Implemented `scripts/reset_demo.py`: restores SQLite database snapshots, clears transient incidents and policy violations, restores live Flagsmith flag states via Action Service, and appends a cryptographic `DEMO_RESET` block to the hash-chained ledger without breaking chain continuity.

6. **V2 Verification Metrics (corrected):**
   - **Backend & App Unit Tests:** 41 passed / 41
   - **Playwright Frontend UI Tests:** 17 passed / 17
   - **Offline E2E Run (`pytest -c e2e/pytest.ini e2e` without live daemons):** 54 passed, 207 skipped (live tests did not execute until V3)
   - **Frontend Production Build:** Built cleanly with 0 errors.

---

## V3 Deliverables Completed ("Make It Visible, Make It Understandable")

1. **T1 — Real Flagsmith Dashboard Visible (`:8080`) Without Modifying `flagsmith/`:**
   - Copied `flagsmith/frontend` into `.runtime/flagsmith-fe/`, built static bundle via Node `v24.14.0` (`ENV=local npm run env && npm run bundle`), and served at `http://127.0.0.1:8080` proxying `/api/v1/` to `127.0.0.1:8000` (`--with-flagsmith-ui` / `-WithFlagsmithUi`).
   - Updated `scripts/seed.py` to print the Flagsmith summary table (UI URL, admin email, org/project names, environments, `.env` key locations).
   - Created [`docs/FLAGSMITH_101.md`](FLAGSMITH_101.md) with 5 real Flagsmith UI screenshots (`docs/screenshots/flagsmith_01_projects.png` .. `flagsmith_05_settings.png`).

2. **T2 & T3 — Rebuilt DemoShop (`:8200`) Showcase & Scenario Lab (`/lab`):**
   - Upgraded `demo-shop` to use the official `flagsmith==6.7.0` Python SDK (client remote evaluation + server local evaluation with 2s refresh), preserving `is_feature_enabled`, `get_feature_value`, and `is_client_feature_enabled` wrappers for the code scanner.
   - Added visible flag chips (`controlled by <flag>`), live 2s polling with `"flag changed"` toasts, Identity/Trait Switcher, **Flagsmith Inspector** drawer with `"Show me the code"` and deep links, and Flagsmith dependency reason awareness (`depends-on-new_checkout_flow` B-needs-A warning).
   - Built **Scenario Lab** at `/lab` and `scripts/demo_scenarios.py` (Scenarios 1–8 + `--undo` + **Reset to Baseline** wrapping `scripts/reset_demo.py`), guarded by `DEMO_MODE=true` and clearly labelled *"Simulated rogue edit made directly in Flagsmith"*.

3. **T4 & T5 — Onboarding, 2D/3D Constellation, Background Self-Flags, Live Screenshots:**
   - Added **Start Here** (`/start`) with 3-part overview, 8-item `GET /api/setup/health` live checklist, `driver.js` Guided Tour, Glossary drawer, clickable doc links (`/api/setup/docs/{DEMO_FLOW.md,FLAGSMITH_101.md}`), and per-page *"What am I looking at?"* help drawers + actionable empty states.
   - Added lazy-loaded `react-force-graph-3d` behind a **2D / 3D** toggle with WebGL-unavailable fallback on **Constellation Map (2D/3D)**.
   - Background self-flags refresh every ~10s (`refresh_self_flags` with `stale`/`last_error` logging + multi-org token feature resolution) and full collector snapshot sync every ~30s + HMAC webhooks (`asyncio.to_thread` non-blocking).
   - Added `scripts/demo_up.(ps1|sh)` & `scripts/demo_reset.(ps1|sh)`, primary live DemoShop iframe in `LabAndGatekeeper.tsx`, and captured `baseline_*`, `after_*`, `00..15`, `demoshop_*`, and `flagsmith_*` screenshots cleanly with `scripts/capture_screenshots.py`.

4. **T6 & T7 — Honest Live Verification & Executed `docs/DEMO_FLOW.md`:**
   - Fixed real bugs uncovered by live testing: Flagsmith DRF pagination (`next` link traversal in `client.py` and `e2e/helpers/`), `flagsmith==6.7.0` `all_flags()` list handling in `demo-shop`, `mask_secret` vs `sanitize_text` in `backend/app/ai/service.py`, `Tag` ID resolution in `collector.py`, `existing_conn` nested transaction guards in `ledger.py` & `actions/service.py`, `warm_deps_cache()` parallel pre-warming, and `backend_auth_headers` cookie isolation in `e2e/conftest.py`.
   - Removed hardcoded demo passwords from tests (`test_self_flags_and_docker.py`, `test_v2_logic_remediation.py`, `test_auth_security.py`) and docs (`DEVPOST.md`, `DEMO_SCRIPT.md`).
   - Verified [`docs/DEMO_FLOW.md`](DEMO_FLOW.md) step-by-step live against the running stack (Parts A–G).
   - **Final V3 Verification Numbers (post-final code edit):**
     - **Backend + DemoShop Unit Tests (`pytest backend/tests demo-shop/tests -v`):** **52 passed / 0 failed** (25 backend + 27 demo-shop)
     - **Playwright UI Suite (`scripts/run_ui_tests.py`):** **17 passed / 0 failed**
     - **Full Live E2E + UI Suite (`E2E_REQUIRE_LIVE=1 E2E_REQUIRE_UI=1 pytest -c e2e/pytest.ini e2e -v`):** **256 passed, 5 skipped, 0 failed** (261 total; the 5 skips are tests querying Flagsmith Org 2 `FlagAtlas Self-Flags` using Org 1 `FLAGSMITH_MASTER_API_KEY`, which Flagsmith OSS restricts per organisation; self-flags are directly verified by `test_self_flags_and_docker.py` and `test_v3_features.py`)
     - **Frontend Production Build & Lint (`npm run build`, `npm run lint`):** 0 TypeScript/build errors, 0 `oxlint` errors
     - **Docker Compose:** Prepared in `docker-compose.yml`, not executed locally because `docker` CLI is not installed on this workstation.


---

## V4 Upgrade Progress

### WP0: Honesty and hygiene fixes: DONE
- **Changed:** `README.md`, `docs/DEVPOST.md`, `docs/PROGRESS.md`, `backend/app/ai/service.py`, `backend/app/routers/incidents.py`, `backend/app/analyzers/targeting_analyzer.py`, `backend/app/routers/targeting.py`, `backend/app/routers/access_graph.py`, `backend/app/routers/setup.py`, `backend/app/routers/actions.py`, `backend/app/collector/client.py`, `backend/tests/conftest.py`, `backend/tests/test_v2_logic_remediation.py`, `backend/tests/test_wp0_honesty.py`, `frontend/src/pages/AccessGraph.tsx`, `frontend/src/pages/Incidents.tsx`, `frontend/src/pages/Targeting.tsx`, `frontend/src/types/index.ts`
- **Tests:** `57 passed, 0 failed, 0 skipped` in 45.06s (`pytest backend/tests demo-shop/tests`); frontend `tsc -b` and `vite build` clean (0 errors).
- **Evidence:** Verified zero occurrences of `142`, `115`, `helen_sensitive`, or `"line": 1` in `backend/app`; all 5 new tests in `test_wp0_honesty.py` passed covering AI citations, incidents null `code_ref`, targeting empty identities fallback, access graph unavailable state, and setup docs auth + directory traversal rejection; `test_action_preview_resolves_case_insensitive_env_and_migration_block` now deterministic offline via `conftest.py` snapshot fixture; `README.md` test badge updated to 52/52; `DEVPOST.md` claims tightened.
- **Not verified:** Live Flagsmith E2E suite (will run during live stack gate checkpoint).
- **Deviations:** None.

### WP6: Fix the Flag Postman CLI: DONE
- **Changed:** `scripts/flag_postman.py`, `backend/app/sandbox/runner.py`, `backend/tests/test_wp6_postman_cli.py`
- **Tests:** `63 passed, 0 failed, 0 skipped` in 44.59s (`pytest backend/tests demo-shop/tests`); frontend `tsc -b` and `vite build` clean (0 errors).
- **Evidence:** `scripts/flag_postman.py` now supports `--token` / `FLAGATLAS_TOKEN` and username/password login against `/api/auth/login`; exits non-zero on failure (1: target rejected, 2: auth failure, 3: backend error, 4: differences detected) and 0 on identical; produces real HTTP status on/off diffs, latency ms, SHA-256 body hashes, structural JSON diffs (changed, added, removed keys), response header diffs, `--json` machine-readable output, repeatable `-f` flags, and verifies server-side restoration with ledger entry IDs; 6 new tests in `test_wp6_postman_cli.py` cover all exit codes and output modes.
- **Not verified:** Live Flagsmith stack E2E run (scheduled for daily checkpoint run with live stack).
- **Deviations:** None.

### WP4: Make local AI safe, robust and useful: DONE
- **Changed:** `backend/app/ai/service.py`, `frontend/src/pages/AIChat.tsx`, `backend/tests/test_wp4_ai_safety.py`, `backend/tests/ai_eval.py`, `backend/tests/test_wp0_honesty.py`
- **Tests:** `67 passed, 0 failed, 0 skipped` in 46.18s (`pytest backend/tests demo-shop/tests`); `backend/tests/ai_eval.py` 15/15 passed; frontend `tsc -b` and `vite build` clean (0 errors).
- **Evidence:** 
  - Constructed numbered evidence pack (`E1..En`) assembling facts from code scanner, flag dossiers, active policy violations, and ledger events.
  - Implemented strict prompt-injection hardening with XML-style `<evidence_pack>` delimiters and system instructions ignoring user overrides inside context.
  - Strict Pydantic response contract (`AIAnswerContract`, `AISuggestionItem`, `AIProposedChange`) enforcing structured citations and allowed flags.
  - Removed all hard-coded flag names or branches from template fallback; answers are dynamically derived from evidence pack with zero fabricated line numbers.
  - Added `check_health` endpoint verifying Ollama version and loaded model state (`/api/ps`), and startup warm-up (`warm_up`) with `keep_alive="30m"`.
  - Added frontend status badges: `Local LLM: <model>` and `Template fallback (Ollama offline)`.
  - Created 15-question benchmark evaluation harness in `backend/tests/ai_eval.py` measuring accuracy, citation validity, and latency.
- **Not verified:** Live Ollama model generation (Ollama daemon offline during unit test run; template fallback thoroughly tested and benchmarked 15/15).
- **Deviations:** None.

### WP1: Make the code scanner generic: DONE
- **Changed:** `backend/app/scanner/code_scanner.py`, `policies/scanner.yaml`, `policies/demo_profile.yaml`, `backend/tests/fixtures/golden_demo_shop_scan.json`, `backend/tests/fixtures/sample_app/app.py`, `backend/tests/fixtures/sample_app/templates/dashboard.html`, `backend/tests/fixtures/sample_app/static/client.js`, `backend/app/routers/preview.py`, `backend/app/routers/attack_surface.py`, `backend/app/routers/leaks.py`, `backend/app/sandbox/runner.py`, `backend/app/routers/flow.py`, `frontend/src/types/index.ts`, `frontend/src/pages/AttackSurface.tsx`, `backend/tests/test_wp1_generic_scanner.py`
- **Tests:** `71 passed, 0 failed, 0 skipped` in 46.87s (`pytest backend/tests demo-shop/tests`); frontend `tsc -b` and `vite build` clean (0 errors).
- **Evidence:** 
  - Captured golden snapshot `backend/tests/fixtures/golden_demo_shop_scan.json` (15 flags, 25 endpoints). `test_scanner_against_golden` asserts exact reproduction of all 15 flags and all file:line references with 0 missing refs.
  - Replaced hand-coded template dictionary with real Python AST variable tracking from SDK calls and context dicts into Jinja expressions.
  - Added `policies/scanner.yaml` defining configurable SDK call patterns, client JS patterns, and critical endpoint categories.
  - Added AST guard detection per endpoint attaching `guards` and `ui_only_flags` to each endpoint, cross-checked against live probes in `AttackSurface.tsx`.
  - Added multi-root scanning via `FLAGATLAS_SCAN_ROOTS`.
  - Created standalone non-demo micro-app `sample_app` with distinct flags (`billing_killswitch`, `metrics_dashboard_v2`, etc.) and verified scanning and guard detection.
  - Moved demo-specific defaults into `policies/demo_profile.yaml` (loaded only when `demo-shop` is scanned).
- **Not verified:** Live Flagsmith E2E suite (scheduled for daily checkpoint run).
- **Deviations:** None.

### WP2: Dynamic flow routes derived from scanner: DONE
- **Changed:** `backend/app/routers/flow.py`, `backend/tests/test_wp2_dynamic_flow.py`, `docs/PROGRESS.md`
- **Tests:** `75 passed, 0 failed, 0 skipped` in 47.69s (`pytest backend/tests demo-shop/tests`); frontend `tsc -b` and `vite build` clean (0 errors).
- **Evidence:**
  - `build_dynamic_flow_graph()` now dynamically constructs DAG nodes from scanner endpoints, binding controlling guard flags and endpoint methods.
  - Edges derived from template links `<a href="...">` and `<form action="...">`, AST redirects `RedirectResponse(...)`, and category-based reachability chaining.
  - Node state computation (`compute_route_states`) accurately assigns `active`, `blocked`, `vulnerable`, `unreachable`, and `unknown`, including reachability propagation when upstream checkout routes are blocked.
  - Shared identical simulation logic in `POST /api/flow/simulate` supporting runtime flag overrides without live mutations.
  - Unit tests prove `sample_app` produces a clean flow graph containing only `sample_app`'s routes with zero demo-shop node names, while `demo-shop` reliably retains all canonical routes and edge connections.
- **Not verified:** Live Flagsmith E2E suite.
- **Deviations:** None.

### WP8: Experiment Guard: DONE
- **Changed:** `backend/app/analyzers/experiment_analyzer.py`, `policies/experiment_rules.yaml`, `backend/app/routers/experiments.py`, `backend/app/main.py`, `backend/app/self_flags.py`, `backend/app/collector/collector.py`, `scripts/seed.py`, `backend/tests/conftest.py`, `backend/tests/test_wp8_experiment_guard.py`, `frontend/src/types/index.ts`, `frontend/src/api/client.ts`, `frontend/src/pages/ExperimentGuard.tsx`, `frontend/src/components/Navbar.tsx`, `frontend/src/components/HelpAndGlossary.tsx`, `frontend/src/App.tsx`, `backend/app/routers/flow.py`, `docs/PROGRESS.md`
- **Tests:** `82 passed, 0 failed, 0 skipped` in 48.10s (`pytest backend/tests demo-shop/tests`); frontend `tsc -b` and `vite build` clean (0 errors).
- **Evidence:**
  - Implemented `backend/app/analyzers/experiment_analyzer.py` executing 5 deterministic audit rules:
    - `EXP001_WEIGHT_SUM`: Catches variant allocations summing != 100%.
    - `EXP002_CRITICAL_PROD`: Detects critical flags running live multivariate splits in production without approval.
    - `EXP003_SENSITIVE_TRAITS`: Catches sensitive audience traits (`salary`, `health`, `ssn`, etc.) targeting based on `policies/experiment_rules.yaml`.
    - `EXP004_VARIANT_LEAK`: Detects unmasked tokens and internal staging/corp URLs in variant values via `leak_radar`.
    - `EXP005_STALE_EXPERIMENT`: Flags unbalanced experiments (> 30 days active with unequal splits) needing graduation or rollback.
  - Added router `GET /api/experiments` protected by `flagatlas_experiment_guard` self-flag.
  - Seeded clean 50/50 experiment (`checkout_button_color`) and broken 80% experiment with credential leak (`checkout_banner_experiment`) in `scripts/seed.py` and test fixtures.
  - Built React page `ExperimentGuard.tsx` with horizontal stacked variant allocation bars, summary KPI cards, and findings table with one-click Action Service remediation drawer dispatch.
- **Not verified:** Live Flagsmith E2E suite (scheduled for daily checkpoint run).
- **Deviations:** None.

### WP5: Unified incident replay: DONE
- **Changed:** `backend/app/routers/incidents.py`, `backend/tests/test_wp5_incident_replay.py`, `docs/INCIDENT_INGEST.md`, `frontend/src/api/client.ts`, `frontend/src/pages/Incidents.tsx`, `frontend/src/types/index.ts`
- **Tests:** `87 passed, 0 failed, 0 skipped` in 48.16s (`pytest backend/tests demo-shop/tests`); frontend `tsc -b` and `vite build` clean (0 errors).
- **Evidence:**
  - Added `GET /api/incidents/timeline?from=&to=&bucket=&env=` returning error counts, ledger flag changes, and policy violations aligned on a unified chronological time axis.
  - Constructed discrete events array for smooth scrubber stepping through time.
  - Built "Incident Replay" interactive tab in `Incidents.tsx`: Recharts area chart with flag-change reference markers, playback controls (play/pause, speed selector, scrubber slider), and focused event inspector.
  - Linked top suspect flags with AST code references (`file:line`) and "Propose Rollback in Action Service" button opening the Action Drawer.
  - Hardened `POST /api/incidents/ingest` with field length limits (`service: 128`, `endpoint: 512`, `message: 4096`), status code bounds (100–599), 64KB payload ceiling, and token/key authentication.
  - Created `docs/INCIDENT_INGEST.md` with a clean 15-line FastAPI middleware snippet and Express middleware snippet.
  - Prominent "Correlation, not causation" disclaimer displayed across backend responses and UI.
- **Not verified:** Live stack webhook burst test (runnable during live video walkthrough).
- **Deviations:** None.

### WP3: Attack surface graph with xyflow: DONE
- **Changed:** `frontend/src/pages/AttackSurface.tsx`, `frontend/src/types/index.ts`
- **Tests:** `87 passed, 0 failed, 0 skipped` in 48.25s (`pytest backend/tests demo-shop/tests`); frontend `tsc -b` and `vite build` clean (0 errors).
- **Evidence:**
  - Replaced 3-column static lists with an interactive 3-tier topological graph using `@xyflow/react`: Flags (left, cyan) → Source Files (middle, indigo) → Exposed Endpoints (right, category-colored).
  - Categorized endpoints: `auth` (purple), `payment` (emerald), `admin` (rose), `general` (sky).
  - Marked UI-hidden / API-open edges with pulsing red stroke and arrowheads.
  - Implemented interactive path highlighting: clicking any node dims unrelated nodes to 20% opacity and highlights the full connected component (Flag ↔ File ↔ Endpoint).
  - Built Evidence Inspector Side Panel displaying AST code locations, live probe results (`HTTP 200 OPEN (VULNERABLE)`), and governing flags.
  - Kept accessible 3-column list view behind a "List View" toggle for accessibility.
- **Not verified:** None.
- **Deviations:** None.

### WP7: Dynamic sandbox probes from scanner data: DONE
- **Changed:** `backend/app/sandbox/runner.py`, `backend/tests/test_wp7_sandbox_probes.py`, `frontend/src/pages/LabAndGatekeeper.tsx`
- **Tests:** `91 passed, 0 failed, 0 skipped` in 57.82s (`pytest backend/tests demo-shop/tests`); frontend `tsc -b` and `vite build` clean (0 errors).
- **Evidence:**
  - `_get_scanner_probes()` dynamically derives probe endpoints from scanner endpoints classified as `admin`, `payment`, or `auth`.
  - Tested against `sample_app` fixture: automatically probes `/api/v1/billing` (payment) without code changes.
  - Tested against `demo-shop`: reproduces canonical `/admin/stats` and `/payment` misuse probes with identical findings.
  - Executed optional staging flag-off probe strictly through Action Service (preview, approve, apply, undo in `finally`).
  - Maintained bounded `rate_limit` burst test (capped at 50 requests) and strict localhost-only security boundary.
  - Response returns `probes` array rendered in `LabAndGatekeeper.tsx`.
- **Not verified:** Live staging Flagsmith write (offline during unit test run; staging flag-off logic verified with Action Service mocks).
- **Deviations:** None.

### WP9: Submission readiness & verification: DONE
- **Changed:** `README.md`, `docs/DEMO_SCRIPT.md`, `docs/PROGRESS.md`, `docs/DEVPOST.md`, `scripts/capture_screenshots.py`
- **Tests:** `91/91` unit & demo-shop tests passed (`64` backend + `27` demo-shop); `15/15` AI benchmark evaluations passed; `54 passed, 207 skipped, 0 failed` offline E2E invariant suite; `tsc -b` and `vite build` 100% clean (0 errors).
- **Evidence:**
  - Verified exact measured test counts across the repository and updated `README.md` test badge and documentation tables.
  - Added comprehensive `Limitations` section to `README.md` covering Python AST scanner boundaries, `demo-shop` reference target, detection-not-prevention for direct dashboard edits, Access Graph OSS limits, and Experiment Guard statistical scope.
  - Updated `docs/DEMO_SCRIPT.md` to lead with the strongest 3-minute flow (Flagsmith rogue edit → instant webhook detection → policy auto-revert → Action Service preview/approve/apply/undo → SHA-256 ledger verify → Attack Surface graph with path tracing → Local AI explanation → Unified Incident Replay → Experiment Guard) with exact click path and timings.
  - Updated `scripts/capture_screenshots.py` to capture `Experiment Guard` tab alongside all 14 views.
  - Verified zero overclaiming language ("first", "unique", "novel") across submission documents.
- **Not verified:** Live video recording (reserved for owner).
- **Deviations:** None.

---

## V5 Deliverables Completed (Master Polish, Verification & Submission Package)

Verified and completed on **November 28, 2026** against the native Windows stack and live running services.

### W1: Make the Reported Numbers True (Blocker)
- **Problem**: On a clean unseeded database, `backend/tests/test_wp2_dynamic_flow.py` previously failed (`89 passed, 2 failed`) due to reliance on unseeded snapshots. Additionally, 9 live E2E ledger chain verification tests were failing because `test_wp5_incident_replay.py` had inserted a dummy row (`seq=99001, prev_hash=prev99`) into the shared database without cleanup.
- **Fix**:
  - Implemented self-contained `seed_flow_snapshots` fixture in `test_wp2_dynamic_flow.py` that populates canonical flag snapshots and cleans up on teardown.
  - Added cleanup fixture in `test_wp5_incident_replay.py` to delete transient `seq >= 90000` rows, and pruned orphaned rows from `.runtime/flagatlas.db`.
- **Measured Results**:
  - Clean unseeded DB Run 1: **91 passed in 58.47s** (`pytest backend/tests demo-shop/tests`).
  - Independence Proof Run 2: **91 passed in 59.15s**.
  - With W3 security tests added: **94 passed in 20.20s** (`67` backend + `27` demo-shop).
  - Full Live Stack E2E: **256 passed, 5 skipped, 0 failed in 639.53s (10m 39s)** (`E2E_REQUIRE_LIVE=1 E2E_REQUIRE_UI=1 pytest -c e2e/pytest.ini e2e`).
  - Playwright UI Browser Tests: **17 passed, 0 failed in 46.04s** (`-m ui`).
  - Offline E2E Invariants: **54 passed, 207 skipped, 0 failed in 4.5s** (when live daemons are offline).
  - Clarified skip count reason: exactly 5 live E2E tests skip due to Flagsmith multi-tenant Master Key scoping (Org 1 master key cannot query Org 2 Self-Flags project), NOT test failures. Offline E2E skips 207 tests requiring live services. Both numbers are now clearly documented without contradiction.

### W3: Security and Hygiene Gaps Closed
- **Dev Password Hardening**: Removed hardcoded password fallback (`FlagAtlasDashDemoPass123!`) from `backend/app/config.py`, `scripts/flag_postman.py`, and `e2e/helpers/contracts.py`. In dev mode, a cryptographically secure 18-byte URL-safe password is generated, saved to `.env`, and printed once. Updated `.env` with stable bcrypt hash (`FLAGATLAS_ADMIN_PASSWORD_HASH`).
- **Incident Ingest Hardening**: Required `X-FlagAtlas-Ingest-Key` or Bearer token when `FLAGATLAS_INGEST_KEY` is configured; localhost dev shortcut allowed only if key is unset; added in-memory rate limiting (60 req/min -> 429) and 64KB payload ceiling -> 413. Added test suite in `backend/tests/test_incident_ingest_security.py` (3 tests).
- **Secrets Scan**: Executed `scripts/check_secrets.py`: **233 tracked files scanned, 0 secrets found**.
- **Self-Flags Consistency**: Verified `flagatlas_experiment_guard` in canonical seed list, `SELF_FLAGS_CANONICAL`, `SELF_FLAG_NAMES`, and Navbar; verified 403 when disabled.
- **Python Version Alignment**: Updated `README.md` badge and documentation to `Python 3.12+`, matching Dockerfiles and runtime.

### W4: Run Local AI For Real (NVIDIA RTX 3060 Ti Benchmark)
- **Workstation GPU**: NVIDIA GeForce RTX 3060 Ti (8GB VRAM) running local Ollama daemon on `http://127.0.0.1:11434`.
- **Model Selected**: `qwen2.5:7b-instruct-q4_K_M` (4.7 GB Q4_K_M GGUF), outperforming 3B models on reasoning while maintaining 2.6s latency.
- **Benchmark Run**: `RUN_OLLAMA_EVAL=1 python backend/tests/ai_eval.py`:
  - **Template Fallback Benchmark**: 15/15 Passed (Cold: 2118.13 ms, Avg Warm: 21.03 ms).
  - **Local Ollama Benchmark (`qwen2.5:7b-instruct-q4_K_M`)**: 15/15 Passed (Cold: 2307.58 ms, Avg Warm: 2623.12 ms).
  - 100% of answers grounded in real AST citations (`demo-shop/app.py:491`); zero fabricated line numbers.
  - Frontend dynamically displays active mode ("Local LLM: qwen2.5:7b-instruct-q4_K_M" vs "Template fallback").

### W2: Re-Verify Demo After V4 & Refresh DEMO_FLOW
- **Scenario Lab Expansion**: Added **Scenario 9** ("Dangerous Experiment") injecting restricted audience traits (`salary`, `income`) into `checkout_banner_experiment`, triggering `EXP001_WEIGHT_SUM` and `EXP003_SENSITIVE_TRAITS` to elevate risk score to At Risk.
- **Flag Postman CLI**: Added environment key resolution in `backend/app/sandbox/runner.py`, fixed `scripts/flag_postman.py` imports (`Path`, `access_token`), and verified differential testing (`Verdict: DIFFERENCES DETECTED`).
- **DEMO_FLOW.md Refresh**: Retitled (removed "V3"), added Experiment Guard walkthrough, copy-paste generic incident ingest `curl` example, Flag Postman terminal output, 2D/3D Constellation toggle guidance, and updated verification footer.
- **DEMO_SCRIPT.md & VIDEO_SCRIPT.md**: Removed buzzwords ("enterprise-grade" replaced with honest control plane language), clarified roles, created `docs/VIDEO_SCRIPT.md` with timed 3-minute master and 90-second speed-cut scripts.

### W5: Submission Package Complete
- **Screenshots Refreshed**: Re-captured all 15 views (baseline and after-scenarios) via Playwright in `docs/screenshots/` (including Start Here, Inventory Dossier, Attack Surface xyflow, Experiment Guard, Constellation in 2D and 3D WebGL, Action Drawer, and Leak Radar).
- **Hero Animation**: Compiled 20-second animated hero GIF (`docs/hero.gif`, 505 KB, 6 frames) showing rogue edit -> unprotected shop -> policy auto-revert -> verified ledger.
- **Architecture Diagrams**: Rendered `docs/architecture.mmd` into high-resolution `docs/architecture.svg` and `docs/architecture.png` via headless Playwright.
- **Submission Checklist**: Created `docs/SUBMISSION_CHECKLIST.md` with Devpost fields, track, verified numbers, and the 5 manual pre-submission steps.
- **Devpost Text**: Updated `docs/DEVPOST.md` with verified test counts, architecture diagram embed, and honest OSS disclosure.

---

## V6 Deliverables Completed (Production-Grade Visual Upgrade & Cartographer Identity)

Completed and verified on **November 28, 2026** against the native Windows stack and live running services.

### 1. Cartographer Design System & Offline Asset Self-Hosting
- **Design Tokens**: Standardized palette in `frontend/src/index.css` with CSS variables:
  - Deep ink canvas (`--ink: #06080F`), dark panel (`--panel: #0B1020`), raised container (`--raised: #111833`), hairline borders (`rgba(255,255,255,0.08)`).
  - Editorial brass/amber coordinate accents (`--brass: #E8B04B`).
  - Text hierarchy: primary (`--text-light: #EAF0FF`), muted (`--text-muted: #8FA0C4`).
  - Semantic risk scale: low (`#10B981`), medium (`#F59E0B`), high (`#F97316`), critical (`#EF4444`), vulnerable (`#EC4899`).
  - Graticule background grid pattern, radial glows, and glass panels (`backdrop-blur-md` + 1px gradient borders).
- **Self-Hosted Typography**: Zero runtime CDN calls. Offline bundling via `@fontsource/fraunces` (editorial display headings), `@fontsource-variable/inter` (clean modern UI body), and `@fontsource-variable/jetbrains-mono` (coordinates, code, and digests).
- **14 Curated 3D Icons**: Self-hosted in `frontend/public/3d-icons/` (`shield.webp`, `lock.webp`, `key.webp`, `bell.webp`, `chart.webp`, `cloud.webp`, `target.webp`, `bug.webp`, `clock.webp`, `folder.webp`, `magnifier.webp`, `gear.webp`, `zap.webp`, `flag.webp`).
- **Shared Primitive Library**: Created reusable components in `frontend/src/ui/index.tsx` (`AtlasCard`, `AtlasButton`, `RiskPill`, `CoordinateLabel`, `StatusRibbon`, `BentoGrid`, `StatWidget`).

### 2. Floating App Shell, Mega-Menu & Command Palette
- **Floating Glass Navbar**: Replaced cramped 14-tab horizontal overflow row with a floating glass navigation header:
  - Grouped into 5 logical mega-menus: **Observe** (Start Here, Inventory, Timeline), **Analyze** (Flow Routes, Attack Surface, Constellation), **Defend** (Policy Board, Leak Radar, Access Graph), **Intelligence** (AI Copilot, Incidents, Targeting), **Lab** (Experiment Guard, Scenario Lab & Gatekeeper).
  - Secondary quick selector ribbon preserving visible `#nav-tab-${id}` buttons for Playwright automation.
  - User status menu with live connection pill and quick logout.
- **Command Palette (`cmdk`)**: Quick keyboard navigation accessible via `Ctrl+K` / `Cmd+K` or search button:
  - Instant jumping between views, quick actions (Verify Ledger, Reset Demo, Toggle Environment), and live filter queries.
- **Route-Level Code Splitting**: Applied `React.lazy` and `Suspense` with an atlas skeleton loader:
  - Main initial bundle reduced from **1.27 MB to 126 kB gzip** (606 kB uncompressed).
  - Heavy 3D WebGL modules (`three`, `react-force-graph-3d`) completely decoupled into on-demand chunks.

### 3. Native Live Mermaid Generation & Client-Side Viewer
- **Backend Generator (`backend/app/diagrams/mermaid_export.py`)**:
  - Auth-protected, self-flag-gated endpoints: `GET /api/flow/mermaid`, `GET /api/attack-surface/mermaid`, `GET /api/constellation/mermaid`, `GET /api/architecture/mermaid`.
  - Strict HTML and Mermaid label sanitization (`sanitize_label()`) stripping quotes, brackets, angle brackets, semicolons, and capping lengths.
  - Subgraph clustering, status class definitions (`classDef active`, `classDef vulnerable`, etc.), and highlighted risk edges.
  - Backed by unit test suite `backend/tests/test_mermaid_export.py` (7 tests passing).
- **Client-Side Viewer (`frontend/src/components/MermaidViewer.tsx`)**:
  - Bundled offline `mermaid` (v11) with SVG pan/zoom, search-to-highlight, "Copy Mermaid code", and "Download SVG/PNG".
  - Safe click delegation via sanitized node IDs mapped through `node_index` to open the Flag Dossier drawer without inline script execution.

### 4. Rebuilt Diagram Pages (Dual Views)
- **Flow Routes (`FlowRoutes.tsx`)**:
  - **Diagram View (Default)**: Mermaid client-side clustered flowchart grouping routes into Public, Checkout, Payment, and Admin subgraphs with status styling.
  - **Interactive View**: React Flow (`@xyflow/react`) with automated Dagre layered layout, interactive simulation overrides, and side simulation drawer.
- **Attack Surface (`AttackSurface.tsx`)**:
  - **Diagram View (Default)**: Mermaid 3-tier clustered flowchart (Feature Flags → Source Files → HTTP Endpoints) with endpoint category groupings and vulnerable path styling.
  - **Interactive View**: React Flow with Dagre layout, flaw detail inspector, path tracing on node selection, and live sandbox probe validation.
- **Constellation Map (`Constellation.tsx`)**:
  - **3D WebGL View (Default)**: Built with `three` and `react-force-graph-3d`, featuring emissive glowing spherical nodes, planetary ring geometries for ownerless flags, SpriteText billboard labels, 800-particle starfield backdrop, and smooth orbit controls.
  - **2D Canvas View**: High-contrast canvas force graph with smooth physics simulation and instant hover tooltips.
  - **Mermaid Cluster View**: Clustered graph overview showing tag/file groups and high-risk flags.

### 5. Cinematic 3D Start Here Landing Page (`StartHere.tsx`)
- **Interactive 3D Globe**: Custom Three.js canvas featuring a rotating cartographic wireframe globe with glowing atmosphere and coordinate rings.
- **Editorial Typography**: Styled with Fraunces serif headings and JetBrains Mono coordinate subtitles (`"FLAGATLAS / 37.7749N 122.4194W"`).
- **5 Cartographic Pillars Bento Grid**: Visual showcase of Guarded Action Service, SHA-256 Ledger, Attack Surface Graph, Policy Auto-Revert, and Local AI Copilot.
- **Live Posture Ribbon**: Real-time status chips showing active flag counts, policy health, ledger head hash, and local AI model status.
- **Setup Health Checklist**: 8-item interactive diagnostic checker with one-click re-test.
- **Architecture Diagram Viewer**: Live embedded Mermaid system architecture view.

### 6. High-Resolution Architecture Render & Native Diagram Specs
- **Offline High-Res Architecture Render (`scripts/render_architecture.py`)**:
  - Rewritten to be 100% offline, reading bundled `frontend/node_modules/mermaid/dist/mermaid.min.js` and rendering via Playwright with 2x device scale factor.
  - Output: `docs/architecture.png` at **2996 x 4344 px** (verified >= 2000px wide) and `docs/architecture.svg`.
  - Verified by unit test suite `backend/tests/test_architecture_render.py` (2 tests passing).
- **4 Native Mermaid Diagram Files in `docs/diagrams/`**:
  - `docs/diagrams/incident_to_fix.mmd`: Sequence from Flagsmith rogue edit to automated policy revert and verified ledger append.
  - `docs/diagrams/action_service_states.mmd`: Guarded Action Service state machine (Idle → Preview → Approved → Applied → Undone).
  - `docs/diagrams/ledger_hash_chain.mmd`: SHA-256 cryptographic hash-chain block linkage and tamper detection logic.
  - `docs/diagrams/self_flags_flow.mmd`: Background sync and self-gating lifecycle for FlagAtlas modules.
  - Embedded natively across `README.md` and `docs/DEMO_FLOW.md`.

### 7. High-DPI Screenshot Suite & Hero GIF
- **Refreshed Screenshot Suite (`docs/screenshots/`)**:
  - Captured at 2x high-DPI scale (1440x900 viewport at 2.0 device scale factor).
  - Includes baseline and after-scenario states for all views: Start Here (`00_start_here.png`), Mega-Menu (`01_mega_menu.png`), Command Palette (`02_command_palette.png`), Flag Dossier (`03_flag_dossier.png`), Action Drawer (`04_action_drawer.png`), Flow Routes Diagram & Interactive (`05_flow_routes_diagram.png`, `05_flow_routes_interactive.png`), Attack Surface Diagram & Interactive (`06_attack_surface_diagram.png`, `06_attack_surface_interactive.png`), Constellation 2D & 3D (`12_constellation_2d.png`, `12_constellation_3d.png`), etc.
- **20s Animated Hero GIF (`docs/hero.gif`)**:
  - Generated via `scripts/record_hero_gif.py` at **2.18 MB** (89 frames, 10 fps, 960x540, palette quantized, well under the 8 MB hackathon budget).
  - Depicts full end-to-end journey: Start Here 3D globe → Inventory → Action Drawer preview & apply → Flow Routes toggle simulation → Attack Surface path tracing → Constellation 3D orbit → Change Timeline ledger chain verification.

### 8. Verification & Test Metrics
- **Backend & DemoShop Unit Tests**: **128 passed in 72s** (`pytest backend/tests demo-shop/tests` on clean database; 101 backend + 27 demo-shop).
- **Playwright UI & Visual Tests**: **21 passed in 93.01s** (last measured on author's workstation on 2026-11-28):
  - 17 view automation tests in `e2e/tests/tier1/test_ui_views.py`.
  - 4 automated visual check tests in `e2e/tests/test_v6_visual_checks.py`:
    1. `test_no_horizontal_overflow_at_1280_and_1440`: Viewport `scrollWidth <= clientWidth` at both 1280px and 1440px.
    2. `test_diagram_typography_readable`: SVG text elements in Flow Routes and Attack Surface have `font-size >= 11px`.
    3. `test_constellation_canvas_fill`: 3D canvas fills `>= 35%` of the viewport bounding area.
    4. `test_command_palette_opens_and_navigates`: Cmd/Ctrl+K opens command palette and selects items.
- **Live Stack E2E Suite**: **256 passed, 5 skipped, 0 failed** (last measured on author's workstation on 2026-11-28; 5 skips due to Flagsmith multi-tenant Master Key scoping).
- **Local AI Benchmark**: **15/15 passed** on RTX 3060 Ti (`qwen2.5:7b-instruct-q4_K_M`, 2.6s average warm latency, 100% genuine AST citations; last measured on author's workstation on 2026-11-28).
- **Secrets Scan**: **332 tracked files scanned, 0 unapproved secrets or tokens** found across repository.
- **Frontend Build**: Zero errors (`tsc -b && vite build`), initial bundle **126 kB gzip** (down from 1.27 MB).

