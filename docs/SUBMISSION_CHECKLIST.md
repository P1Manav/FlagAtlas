# FlagAtlas: Final Submission Checklist (WeMakeDevs "Toggle Wars")

> Submission tracking for **FlagAtlas** (Track 03: "Build on Open Source Flagsmith", Deadline: Nov 29, 2026).
> Everything is verified locally against the live stack with real numbers.

---

## 📋 Devpost Submission Fields

| Field | Submission Value | Notes |
|---|---|---|
| **Project Title** | `FlagAtlas` | Exact name |
| **Tagline** | `Cryptographic Security, Analysis, and Visualization Control Plane for Self-Hosted Flagsmith` | Max 100 chars |
| **Track** | `Track 03: "Build on Open Source Flagsmith"` | Official track |
| **Built With** | `Python`, `FastAPI`, `Flagsmith`, `React 19`, `TypeScript`, `Tailwind CSS`, `SQLite`, `Ollama`, `Playwright`, `Three.js`, `React Flow` | All free & OSS |
| **Repository URL** | `https://github.com/<owner>/FlagAtlas` | *[Owner adds before submitting]* |
| **Demo Video Link** | `https://youtu.be/...` or `https://www.loom.com/...` | *[Owner records & adds before submitting]* — see `docs/VIDEO_SCRIPT.md` |
| **License** | `Apache-2.0` | Present in root `LICENSE` |
| **Hero Media** | `docs/hero.gif` & `docs/architecture.png` | Ready for Devpost gallery |

---

## 🔬 Verified Test Numbers (100% Measured Locally)

Every number below was executed and verified on this workstation (NVIDIA RTX 3060 Ti, Windows 11, Python 3.12, Node 24):

| Suite | Command | Result | Pass Rate |
|---|---|---|---|
| **Unit & App Tests** | `pytest backend/tests demo-shop/tests` | **94 passed, 0 failed** in 20.20s | **100%** (Clean DB reproducible) |
| **Live Stack E2E** | `E2E_REQUIRE_LIVE=1 E2E_REQUIRE_UI=1 pytest -c e2e/pytest.ini e2e` | **256 passed, 5 skipped, 0 failed** in 639.53s | **100% of runnable** (5 skips due to Org 1/Org 2 master key isolation) |
| **Offline Invariant E2E** | `pytest -c e2e/pytest.ini e2e` | **54 passed, 207 skipped, 0 failed** in 4.5s | **100% of offline** (207 require live daemons) |
| **Playwright UI Tests** | `pytest -c e2e/pytest.ini -m ui e2e/tests/tier1/` | **17 passed, 0 failed** in 46.04s | **100%** |
| **Local AI Benchmark** | `RUN_OLLAMA_EVAL=1 python backend/tests/ai_eval.py` | **15/15 passed** (RTX 3060 Ti, `qwen2.5:7b-instruct-q4_K_M`) | **100%** (2.6s avg warm latency, 100% genuine AST citations) |
| **Secrets Security Scan** | `python scripts/check_secrets.py` | **233 tracked files scanned, 0 secrets found** | **100% Clean** |

---

## 📦 Submission Artifacts Checklist

- [x] **Architecture Diagram**:
  - Mermaid source: `docs/architecture.mmd`
  - High-res vector SVG: `docs/architecture.svg`
  - High-res image PNG: `docs/architecture.png`
- [x] **Hero Animation**:
  - 20-second animated loop: `docs/hero.gif`
- [x] **Screenshot Gallery**:
  - Baseline screens (all 14 tabs): `docs/screenshots/baseline_*.png`
  - After-scenarios screens: `docs/screenshots/after_*.png`
  - 2D / 3D Constellation views: `docs/screenshots/*12_constellation*.png`
  - Flagsmith Inspector & Scenario Lab: `docs/screenshots/demoshop_*.png`
  - Action Drawer & Flag Dossier: `docs/screenshots/03_flag_dossier.png`, `docs/screenshots/04_action_drawer.png`
- [x] **Video Scripts**:
  - Timed 3-minute master presentation script: `docs/VIDEO_SCRIPT.md`
  - 90-second speed-cut script: `docs/VIDEO_SCRIPT.md` (Section 2)
  - Pre-recording checklist and click sequence: `docs/VIDEO_SCRIPT.md` (Section 1 & 4)
- [x] **Beginner & Reviewer Guides**:
  - Complete walkthrough: `docs/DEMO_FLOW.md`
  - Conceptual primer: `docs/FLAGSMITH_101.md`
  - Incident ingestion guide: `docs/INCIDENT_INGEST.md`
  - Milestone progress & truth: `docs/PROGRESS.md`
  - Devpost writeup: `docs/DEVPOST.md`
- [x] **Code & Security Hygiene**:
  - Dev password hardcoded fallback removed; random secure generation in dev mode.
  - Incident ingest hardened with authentication, rate limit (60/min), and 64KB payload cap.
  - Python version aligned (`Python 3.12+`).
  - No secret leaks across 233 files.

---

## 🚀 5 Manual Pre-Submission Steps for the Owner

Follow these exact 5 steps before the deadline on Nov 29, 2026:

### Step 1: Record the 3-Minute Demo Video
- Open `docs/VIDEO_SCRIPT.md` and follow the timed shot list.
- Keep 3 tabs ready: Flagsmith (`:8080`), DemoShop (`:8200`), FlagAtlas (`:5173`).
- Hit the 4 hero moments:
  1. Rogue edit in Flagsmith → instant auto-revert via Policy Engine (`0:00 - 0:30`).
  2. Flagsmith-on-Flagsmith self-flag toggle → page disappears in FlagAtlas (`0:30 - 0:50`).
  3. Action Drawer (Preview, Approve, Apply drift guard, Undo) + Verify Ledger Chain (`0:50 - 1:20`).
  4. Attack Surface xyflow path trace + Incident Replay scrubber + Experiment Guard (`1:20 - 2:45`).
- Close with: *"Detects fast, fixes safely, proves history"* (`2:45 - 3:00`).

### Step 2: Upload Video & Grab the Link
- Upload to YouTube (Unlisted or Public) or Loom.
- Copy the share URL and paste it into Devpost and into the table above.

### Step 3: Run Baseline Demo Reset
- Before leaving the machine or recording another take:
  ```powershell
  .\scripts\demo_reset.ps1
  ```
  *(Confirms ledger verification `valid=True` and resets flags).*

### Step 4: Verify Local Git State
- Run:
  ```powershell
  git status
  ```
- Confirm `.env`, `.runtime/`, `*.db`, `node_modules/`, `frontend/dist/` are properly ignored.
- Confirm only tracked code and documentation changes are staged.

### Step 5: Push to Remote & Submit Devpost
- When satisfied with the video and code:
  ```powershell
  git add .
  git commit -m "feat(v5): master polish, verification, and submission package"
  git push origin master
  ```
  *(Remember: push is manually executed by you, never automated).*
- Copy contents of `docs/DEVPOST.md` into the Devpost submission editor, attach `docs/architecture.png` and `docs/hero.gif`, paste the video URL, and click **Submit**!
