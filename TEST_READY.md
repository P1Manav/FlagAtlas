# FlagAtlas E2E Test Suite Readiness (`TEST_READY.md`)

**Status:** READY FOR PROGRESSIVE EXECUTION (`E2E-1` Complete)  
**Test Framework:** `pytest` (`e2e/pytest.ini`) + `httpx` + `pyyaml` + optional `playwright`  
**Bytecode Guard:** `PYTHONDONTWRITEBYTECODE=1` + `sys.dont_write_bytecode = True` in `e2e/conftest.py`  
**Zero Internal Imports:** Verified via AST scan across `e2e/` (`backend`, `demo_shop`, `app`, `flagsmith` forbidden)

---

## 1. Exact Test Runner Commands (Windows)

> **Warning:** On this host, bare `pytest` on `PATH` points to Anaconda (`C:\Users\Maxpr\anaconda3\Scripts\pytest.exe`). Always invoke Python explicitly via `.venv\Scripts\python.exe -m pytest` (or `python -m pytest` fallback).

### Offline / Infrastructure Self-Tests (Pre-M1 & CI)
```powershell
$env:PYTHONDONTWRITEBYTECODE="1"
python -m pytest -c d:\Projects\FlagAtlas\e2e\pytest.ini d:\Projects\FlagAtlas\e2e\tests\test_e2e_infra_self.py -v
```

### Progressive Suite Run (Passes Offline/M1, Skips Unstarted Services Cleanly)
```powershell
$env:PYTHONDONTWRITEBYTECODE="1"
.venv\Scripts\python.exe -m pytest -c d:\Projects\FlagAtlas\e2e\pytest.ini d:\Projects\FlagAtlas\e2e -v
```

### Milestone Gates (Fail Hard if Required Services/Artifacts Are Down)
- **Setup Gate (`M1`):**
  ```powershell
  $env:PYTHONDONTWRITEBYTECODE="1"; $env:E2E_REQUIRE_LIVE_TIERS="setup"
  .venv\Scripts\python.exe -m pytest -c d:\Projects\FlagAtlas\e2e\pytest.ini d:\Projects\FlagAtlas\e2e -m setup -v
  ```
- **P0 Gate (`M1–M3`, including 3-Min `DEMO_SCRIPT.md` Journey):**
  ```powershell
  $env:PYTHONDONTWRITEBYTECODE="1"; $env:E2E_REQUIRE_LIVE_TIERS="setup,p0"
  .venv\Scripts\python.exe -m pytest -c d:\Projects\FlagAtlas\e2e\pytest.ini d:\Projects\FlagAtlas\e2e -m "setup or p0" -v
  ```
- **Full Stack Gate (`M5` Final):**
  ```powershell
  $env:PYTHONDONTWRITEBYTECODE="1"; $env:E2E_REQUIRE_LIVE="1"
  .venv\Scripts\python.exe -m pytest -c d:\Projects\FlagAtlas\e2e\pytest.ini d:\Projects\FlagAtlas\e2e -v
  ```
  *(Add `$env:E2E_REQUIRE_UI="1"` once `playwright` is installed in `.venv` to enforce all 17 `@pytest.mark.ui` browser tests.)*

---

## 2. Coverage Summary (`pytest --collect-only` Verified)

| Suite / Tier | Marker | Collected Count | Required Threshold | Scope |
|---|---|---:|---:|---|
| **Infra Self-Tests** | *(unmarked)* | **27** | — | Allowlist positive/negative, canonical HMAC signer, AST zero-internal-import scan, `pytest.ini` markers, `flagsmith/` hygiene, Tier 1–4 thresholds |
| **Tier 1 (EP Happy Path)** | `@pytest.mark.tier1` | **100** | `>= 100` | 5 contract/happy-path tests per feature (`F0.1`–`F16`) |
| **Tier 2 (BVA / Error / Security)** | `@pytest.mark.tier2` | **102** (100 funcs) | `>= 100` | OSS limits (`C1`–`C11`), auth `401`, secret masking, `diff_hash` drift, `auto_revert` loop guard, AI prompt injection & `"I don't know"`, non-localhost rejection, `/admin/stats`, migration block |
| **Tier 3 (Pairwise Integration)** | `@pytest.mark.tier3` | **22** | `>= 22` | Cross-feature flows `P3-1` through `P3-22` |
| **Tier 4 (Real-World Scenarios)** | `@pytest.mark.tier4` | **10** | `>= 10` | `S4-1a`/`S4-1b` (`docs/DEMO_SCRIPT.md`), drift guard (`S4-2`), incident rollback (`S4-3`), P1 audit (`S4-4`), sandbox & migration gatekeeper (`S4-5`), `demo-shop` (`S4-6`), self-flags (`S4-7`), injection defense (`S4-8`), perimeter auth (`S4-9`) |
| **Total Collected** | **All** | **261** | **`>= 232` (T1–T4 = 234)** | **234 Tier 1–4 items + 27 Infra Self-Tests** |

**Priority & Capability Breakdown (`--collect-only`):**
- `setup`: 40 | `p0`: 98 | `p1`: 58 | `p2`: 38
- `live`: 207 | `ui`: 17

---

## 3. Feature Checklist (`F0.1`–`F16`)

| Feature | Priority | Tier 1 | Tier 2 | Tier 3 | Tier 4 |
|---|---|:---:|:---:|:---:|:---:|
| `F0.1` Git Hygiene, Env, Compose & Local Runner | `setup` | 5 | 5 | — | — |
| `F0.2` Flagsmith Live Verification & `docs/API_NOTES.md` | `setup` | 5 | 5 | `P3-20` | — |
| `F0.3` Seed Script & FlagAtlas Self-Flags | `setup` | 5 | 5 | `P3-5`, `P3-9` | `S4-7` |
| `F0.4` `demo-shop` Target Application | `setup` | 5 | 5 | `P3-7`, `P3-11`, `P3-14`, `P3-19` | `S4-1`, `S4-3`, `S4-5`, `S4-6` |
| `F1` Collector & Hash-Chained Ledger | `p0` | 5 | 5 | `P3-1`, `P3-2`, `P3-4`, `P3-6`, `P3-7`, `P3-11`, `P3-13`, `P3-20` | `S4-1`, `S4-2`, `S4-3`, `S4-8` |
| `F2` Code Scanner & Deterministic Analyzers | `p0` | 5 | 5 | `P3-2`, `P3-3`, `P3-6`, `P3-9`, `P3-14`, `P3-17` | `S4-1`, `S4-4`, `S4-8` |
| `F3` YAML Policy Engine & Action Service | `p0` | 5 | 5 | `P3-4`, `P3-8`, `P3-10`, `P3-13`, `P3-15`, `P3-16` | `S4-1`, `S4-2`, `S4-3`, `S4-5` |
| `F4` Local AI Service & Template Fallback | `p0` | 5 | 5 | `P3-6` | `S4-1`, `S4-8` |
| `F5` Flag Inventory & Flag Dossier UI/API | `p0` | 5 | 5 | `P3-3`, `P3-12`, `P3-17` | `S4-1`, `S4-8`, `S4-9` |
| `F6` Animated Change Timeline & Leak Radar UI | `p0` | 5 | 5 | `P3-1`, `P3-2`, `P3-5` | `S4-1`, `S4-2`, `S4-4`, `S4-8` |
| `F7` Policy Board, Flow Routes & Attack Surface Graph | `p0` | 5 | 5 | `P3-3`, `P3-14`, `P3-15` | `S4-1`, `S4-6`, `S4-9` |
| `F8` Live P0 E2E & `docs/DEMO_SCRIPT.md` Gate | `p0` | 5 | 5 | `P3-1`..`P3-6`, `P3-12` | `S4-1a`, `S4-1b` |
| `F9` AI Agent Chat | `p1` | 5 | 5 | `P3-6`, `P3-21` | `S4-1`, `S4-3`, `S4-8` |
| `F10` Incident View | `p1` | 5 | 5 | `P3-7`, `P3-8`, `P3-21` | `S4-3` |
| `F11` 3D Constellation (with 2D Fallback) | `p1` | 5 | 5 | `P3-17` | `S4-4` |
| `F12` Access & Key Graph | `p1` | 5 | 5 | `P3-18` | `S4-4` |
| `F13` Sensitive Targeting & Sample Audience Breakdown | `p1` | 5 | 5 | `P3-9` | `S4-4` |
| `F14` Sandbox Lab & Flag Postman CLI | `p2` | 5 | 7 | `P3-11`, `P3-14` | `S4-5` |
| `F15` Component Preview & Migration Gatekeeper | `p2` | 5 | 5 | `P3-10`, `P3-19`, `P3-22` | `S4-5` |
| `F16` Final Docs, Hygiene & Whole-Project Audit | `p2` | 5 | 5 | — | All |

---

## 4. Current Verification Status

- **Offline Collection & Self-Tests:** Verified (`261` collected; `27/27` infra self-tests passing).
- **Non-Live & Early M1 Workspace Checks:** Verified (`43 passed, 218 skipped` cleanly when localhost ports `8000`, `8080`, `8100`, `8200`, `5173` and pending M2–M5 artifacts are not yet up).
- **Hard-Fail Live Gate Proof (`E2E_REQUIRE_LIVE=1`):** Verified (`flagsmith_api not listening at 127.0.0.1:8000 (set E2E_REQUIRE_LIVE=1 to fail)`).
- **Live Stack Verification:** Awaits M1–M5 service startup; run the progressive Milestone Gate commands above as each milestone completes.
