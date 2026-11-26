# FlagAtlas E2E Test Infrastructure (`TEST_INFRA.md`)

## 1. Philosophy: Opaque-Box, Requirement-Driven E2E Testing

The FlagAtlas E2E suite in `d:\Projects\FlagAtlas\e2e\` is **strictly opaque-box and requirement-driven**:
- **Zero internal imports:** Tests interact exclusively through public HTTP APIs (`httpx`), CLI scripts (`subprocess`), filesystem artifacts, and browser UI (`playwright`). Importing `backend`, `demo_shop`, `app`, or `flagsmith` is forbidden and verified automatically via AST inspection in `e2e/tests/test_e2e_infra_self.py`.
- **Systematic Test Design Methods:**
  - **Tier 1 — Category-Partition / Equivalence Partitioning (`@pytest.mark.tier1`, 100 tests):** Happy-path contract verification across every Feature Inventory item (`F0.1`–`F0.4`, `F1`–`F16`, 5 tests per feature).
  - **Tier 2 — Boundary Value Analysis & Negative / Security Edge Cases (`@pytest.mark.tier2`, 100 test functions / 102 parametrized items):** Auth enforcement (`401`), Flagsmith OSS limits (`C1`–`C11`), secret masking, `diff_hash` mismatch & out-of-band drift (`409`), `auto_revert` loop guard, AI prompt-injection & `"I don't know"`, non-localhost sandbox rejection, UI-hidden `/admin/stats` API-open flaw, and unapplied migration blocking.
  - **Tier 3 — Pairwise Cross-Feature Integration (`@pytest.mark.tier3`, 22 tests):** Multi-component interactions (`P3-1` through `P3-22`) linking Flagsmith, Collector, Hash-Chained Ledger, Scanners, Policy Engine, Action Service, Local AI, `demo-shop`, Incident View, Access & Key Graph, Sensitive Targeting, Sandbox/Flag Postman, and Migration Gatekeeper.
  - **Tier 4 — Real-World Workload & User Journeys (`@pytest.mark.tier4`, 10 tests):** End-to-end operator workflows (`S4-1` through `S4-9`), explicitly including the 3-minute `docs/DEMO_SCRIPT.md` live story (`S4-1a` API + `S4-1b` UI).
  - **Infra Self-Tests (`e2e/tests/test_e2e_infra_self.py`, 27 collected items):** Offline verification of the localhost allowlist, canonical HMAC-SHA256 webhook signer, AST zero-internal-import boundary, marker completeness, bytecode suppression, and tier count thresholds.

---

## 2. Feature Inventory to Tier Coverage Matrix

| Feature ID | Title | Priority | Tier 1 (EP) | Tier 2 (BVA/Error) | Tier 3 (Pairwise) | Tier 4 (Scenarios) |
|---|---|---|---|---|---|---|
| `F0.1` | Git Hygiene, Env, Compose & Local Runner | `setup` | 5 | 5 | — | — |
| `F0.2` | Flagsmith Live Verification & `docs/API_NOTES.md` | `setup` | 5 | 5 | `P3-20` | — |
| `F0.3` | Seed Script & FlagAtlas Self-Flags | `setup` | 5 | 5 | `P3-5`, `P3-9` | `S4-7` |
| `F0.4` | `demo-shop` Target Application | `setup` | 5 | 5 | `P3-7`, `P3-11`, `P3-14`, `P3-19` | `S4-1`, `S4-3`, `S4-5`, `S4-6` |
| `F1` | Collector & Hash-Chained Ledger | `p0` | 5 | 5 | `P3-1`, `P3-2`, `P3-4`, `P3-6`, `P3-7`, `P3-11`, `P3-13`, `P3-20` | `S4-1`, `S4-2`, `S4-3`, `S4-8` |
| `F2` | Code Scanner & Deterministic Analyzers | `p0` | 5 | 5 | `P3-2`, `P3-3`, `P3-6`, `P3-9`, `P3-14`, `P3-17` | `S4-1`, `S4-4`, `S4-8` |
| `F3` | YAML Policy Engine & Action Service | `p0` | 5 | 5 | `P3-4`, `P3-8`, `P3-10`, `P3-13`, `P3-15`, `P3-16` | `S4-1`, `S4-2`, `S4-3`, `S4-5` |
| `F4` | Local AI Service & Template Fallback | `p0` | 5 | 5 | `P3-6` | `S4-1`, `S4-8` |
| `F5` | Flag Inventory & Flag Dossier UI/API | `p0` | 5 | 5 | `P3-3`, `P3-12`, `P3-17` | `S4-1`, `S4-8`, `S4-9` |
| `F6` | Animated Change Timeline & Leak Radar UI | `p0` | 5 | 5 | `P3-1`, `P3-2`, `P3-5` | `S4-1`, `S4-2`, `S4-4`, `S4-8` |
| `F7` | Policy Board, Flow Routes & Attack Surface Graph | `p0` | 5 | 5 | `P3-3`, `P3-14`, `P3-15` | `S4-1`, `S4-6`, `S4-9` |
| `F8` | Live P0 E2E & `docs/DEMO_SCRIPT.md` Gate | `p0` | 5 | 5 | `P3-1`..`P3-6`, `P3-12` | `S4-1a`, `S4-1b` |
| `F9` | AI Agent Chat | `p1` | 5 | 5 | `P3-6`, `P3-21` | `S4-1`, `S4-3`, `S4-8` |
| `F10` | Incident View | `p1` | 5 | 5 | `P3-7`, `P3-8`, `P3-21` | `S4-3` |
| `F11` | 3D Constellation (with 2D Fallback) | `p1` | 5 | 5 | `P3-17` | `S4-4` |
| `F12` | Access & Key Graph | `p1` | 5 | 5 | `P3-18` | `S4-4` |
| `F13` | Sensitive Targeting & Sample Audience Breakdown | `p1` | 5 | 5 | `P3-9` | `S4-4` |
| `F14` | Sandbox Lab & Flag Postman CLI | `p2` | 5 | 5 (7 collected) | `P3-11`, `P3-14` | `S4-5` |
| `F15` | Component Preview & Migration Gatekeeper | `p2` | 5 | 5 | `P3-10`, `P3-19`, `P3-22` | `S4-5` |
| `F16` | Final Docs, Hygiene & Whole-Project Audit | `p2` | 5 | 5 | — | All scenarios |
| **Total** | **20 Functional Features + Infra Self-Tests** | **All** | **100** | **102 (100 funcs)** | **22** | **10** |

---

## 3. Test Architecture & Runner Commands

### Layout
- `d:\Projects\FlagAtlas\e2e\pytest.ini` — Standalone pytest config (`testpaths = tests`, `pythonpath = .`, `--strict-markers`, `asyncio_mode = auto`, `cache_dir = .pytest_cache`, `norecursedirs = ../flagsmith ../.venv ../.runtime .pytest_cache __pycache__`).
- `d:\Projects\FlagAtlas\e2e\pyproject.toml` — Isolated E2E manifest (`pytest>=8.0`, `pytest-asyncio>=0.23`, `httpx>=0.27`, `pyyaml>=6.0`, optional `playwright>=1.48`).
- `d:\Projects\FlagAtlas\e2e\conftest.py` — Sets `sys.dont_write_bytecode = True`, loads `.env` read-only (never mutates `.env`), validates all URLs via `allowlist.py` at session start, exposes HTTPX clients, auth fixtures, progressive readiness gating, optional Playwright `ui_page` fixture, and `restore_flag_state`.
- `d:\Projects\FlagAtlas\e2e\helpers\`
  - `allowlist.py` — Strict localhost-only URL validator.
  - `ports.py` — Localhost TCP readiness probes & progressive tier gating.
  - `state_guard.py` — Snapshot & guaranteed `finally` restore of Flagsmith feature states.
  - `contracts.py` — Service URLs, synthetic fake test secrets/PII, canonical HMAC-SHA256 webhook signer, AST zero-internal-import scanner, hash-chain verifier.
  - `api_flows.py` — Opaque-box Flagsmith Admin API & FlagAtlas Backend HTTP helpers.
- `d:\Projects\FlagAtlas\e2e\tests\` — `test_e2e_infra_self.py`, `tier1/`, `tier2/`, `tier3/`, `tier4/`.

### Windows Execution & `PYTHONDONTWRITEBYTECODE=1`
> **IMPORTANT PATH WARNING:** On this host, bare `pytest` on `PATH` resolves to Anaconda (`C:\Users\Maxpr\anaconda3\Scripts\pytest.exe`), which lacks the project's Python 3.11 / `.venv` packages. **Always** invoke:
> - Primary (once M1 creates `.venv`):
>   `PYTHONDONTWRITEBYTECODE=1 .venv\Scripts\python.exe -m pytest -c e2e/pytest.ini e2e -v`
> - Fallback (system Python 3.11):
>   `PYTHONDONTWRITEBYTECODE=1 python -m pytest -c e2e/pytest.ini e2e -v`

In PowerShell:
```powershell
$env:PYTHONDONTWRITEBYTECODE="1"
.venv\Scripts\python.exe -m pytest -c d:\Projects\FlagAtlas\e2e\pytest.ini d:\Projects\FlagAtlas\e2e -v
```

### Progressive Execution Modes & Gating Variables
| Env Variable | Default | Effect |
|---|---|---|
| `E2E_REQUIRE_LIVE` | unset (`0`) | When `1`/`true`, any unstarted target port or missing milestone artifact **fails hard** instead of skipping. |
| `E2E_REQUIRE_LIVE_TIERS` | unset | Comma-separated priority tiers (e.g. `setup,p0`) that fail hard if their required services/artifacts are missing. |
| `E2E_REQUIRE_UI` | unset (`0`) | When `1`/`true`, `@pytest.mark.ui` fails if `playwright` Python package or Chromium browser is unavailable; otherwise skips cleanly. |

1. **Offline / Infra Mode (Pre-M1):**
   `python -m pytest -c e2e/pytest.ini e2e/tests/test_e2e_infra_self.py -v`
2. **M1 Setup Gate (`Flagsmith` `:8000/:8080` + `demo-shop` `:8200`):**
   `$env:E2E_REQUIRE_LIVE_TIERS="setup"; .venv\Scripts\python.exe -m pytest -c e2e/pytest.ini e2e -m setup -v`
3. **M1–M3 P0 Gate (`+ FlagAtlas Backend :8100`, `Frontend :5173`):**
   `$env:E2E_REQUIRE_LIVE_TIERS="setup,p0"; .venv\Scripts\python.exe -m pytest -c e2e/pytest.ini e2e -m "setup or p0" -v`
4. **Full Stack M5 Final Gate:**
   `$env:E2E_REQUIRE_LIVE="1"; .venv\Scripts\python.exe -m pytest -c e2e/pytest.ini e2e -v`

---

## 4. Localhost-Only Target Allowlist Contract

Defined in `e2e/helpers/allowlist.py` and enforced in `pytest_configure` and `state_guard.py`:
- Permitted schemes: `{"http", "https"}`
- Permitted hostnames: `{"127.0.0.1", "localhost", "::1"}`
- Rejected immediately (`LocalhostAllowlistError`): external hosts (`example.com`, `api.flagsmith.com`), cloud metadata (`169.254.169.254`), RFC1918 (`10.0.0.0/8`, `192.168.0.0/16`), wildcard (`0.0.0.0`), non-loopback `127.0.0.2`, userinfo confusion (`localhost@evil.com`), backslashes, and control characters (`\r`, `\n`, `\x00`).

---

## 5. Non-Destructive Flagsmith State Restoration Contract

Implemented in `e2e/helpers/state_guard.py` via the `restore_flag_state` fixture:
1. Before any test mutates a Flagsmith feature state (directly or via Action Service), it snapshots `(environment_api_key, feature_state_id, enabled, feature_state_value)`.
2. During `try ... finally` teardown, `restore_all()` re-reads live Flagsmith state; if `(enabled, feature_state_value)` differs from the snapshot, it `PATCH`es `/api/v1/environments/{api_key}/featurestates/{id}/` back to original values and triggers `POST /api/collector/sync` so FlagAtlas converges cleanly.
3. Non-mutating features (`POST /api/flow/simulate`, `POST /api/ai/chat`, `GET /api/preview/components`) assert `before == after` against Flagsmith `:8000`.

---

## 6. Verified Flagsmith OSS (`v2.295.2`) Constraints (`C1`–`C11`)

Tests explicitly respect and verify Flagsmith OSS boundaries without assuming Enterprise features:
- `C1`: `MAX_PROJECTS_IN_FREE_PLAN = 1` (`403` on 2nd project in same org; uses 2 orgs: `DemoShop Org` and `FlagAtlas Control Org`).
- `C2`: OSS `/api/v1/organisations/{id}/audit/` returns `count: 0, results: []` — FlagAtlas's hash-chained Ledger (`F1`) is the source of truth.
- `C3`: `IS_RBAC_INSTALLED = False` (`is_admin: false` on `MasterAPIKey` returns `400`).
- `C4`: `WORKFLOWS_LOGIC_INSTALLED = False` (no native Flagsmith Change Requests; Action Service `F3` owns approvals).
- `C5`: No `last_used` field on `MasterAPIKey` or `EnvironmentAPIKey` (`F12` must never fabricate `last_used`).
- `C6`: `MasterAPIKey` cannot list `/master-api-keys/` (`401`/`403`); `Token` auth from `/api/v1/auth/login/` is used.
- `C7`: Environment lookup uses `api_key` string (`400` without `?project=`, `404` on integer id).
- `C8`: Localhost webhooks require `SSRF_ALLOWED_HOSTS` + `flagsmith-task-processor`.
- `C9`: Webhook HMAC uses `hmac.new(secret, json.dumps(data, sort_keys=True), sha256).hexdigest()` in `X-Flagsmith-Signature`; polling complements missing tag/owner/segment webhooks.
- `C10`: `MAX_SEATS_IN_FREE_PLAN = 1` on email invites (multi-user seeding uses invite links).
- `C11`: Client keys (`!ser.`) omit `is_server_key_only=True` flags and return `401`/`403` on `/api/v1/environment-document/`.

---

## 7. Real-World Application Scenarios (Tier 4)

- **`S4-1a` & `S4-1b` (`docs/DEMO_SCRIPT.md` 3-Minute Story):** Leak fake secret into client-visible flag & switch off payment protection in Flagsmith -> Collector & Ledger capture SHA-256 chain -> Leak Radar (masked secret), Policy Board, Flow Simulate & Attack Surface light up -> AI explains risk citing code -> Diff-bound Action Service `preview -> approve -> apply` restores green state & verifies hash chain (plus Playwright UI walkthrough).
- **`S4-2` Out-of-Band Drift & Conflict Guard:** External Flagsmith edit between `preview` and `apply` triggers `409` drift block until fresh `diff_hash_2` is approved.
- **`S4-3` Checkout Incident Triage & Correlated Rollback (P1):** Risky checkout flag flip + `demo-shop` `/checkout/new` 500 -> Incident View correlation ranking -> AI explanation -> Action rollback.
- **`S4-4` Security & Privacy Audit Across P1 Views:** Constellation + Access & Key Graph (no fake `last_used`) + Sensitive Targeting (sample-data label & masked PII).
- **`S4-5` Sandbox Hardening & Migration Gatekeeper CI Flow (P2):** Unapplied migration blocked by CLI + Action Service; sandbox `misuse`/`tamper`/`rate_limit` + Postman diff/restore; external hosts rejected.
- **`S4-6` `demo-shop` Shopper & Admin Exposure Journey:** End-to-end shopper routes + UI-hidden/API-open `/admin/stats` confirmation.
- **`S4-7` Self-Flagging Module Lifecycle:** Toggling `FlagAtlas Control Org` module switches cleanly gates & restores modules.
- **`S4-8` Prompt Injection & Secret Exfiltration Defense:** Adversarial instructions & fake secrets in Flagsmith values are masked everywhere with zero unauthorized writes.
- **`S4-9` Unauthenticated Perimeter Gate:** Unauthenticated requests across all protected API & UI routes are blocked (`401` / login redirect).
