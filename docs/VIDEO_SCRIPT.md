# FlagAtlas: Video Presentation Script & Recording Guide

> Master video recording script for **FlagAtlas** (WeMakeDevs "Toggle Wars" Hackathon, Track 03: "Build on Open Source Flagsmith").
> Includes a full **3-Minute Master Walkthrough**, a **90-Second Speed Cut**, and a **Pre-Recording Checklist**.

---

## 📋 Pre-Recording Checklist

Before hitting record, run through this 2-minute checklist to ensure a clean, reproducible take:

1. **Resolution & Scaling**:
   - Set screen resolution to **1920 × 1080** (1080p).
   - Set browser zoom to **100%** (press `Ctrl + 0`).
   - Hide browser bookmark bars (`Ctrl + Shift + B`) and notification popups.
2. **Clean Baseline Reset**:
   - Run in terminal:
     ```powershell
     .\scripts\demo_reset.ps1
     ```
     *(Linux/macOS: `./scripts/demo_reset.sh`)*
   - This restores all 22 DemoShop flags, clears transient incidents/violations, and records a verified `DEMO_RESET` block in the ledger.
3. **Browser Tab Setup (3 Tabs Side-by-Side or Quick-Switch)**:
   - **Tab 1**: FlagAtlas Dashboard (`http://127.0.0.1:5173`) — start on **Start Here** or **Policy Board**.
   - **Tab 2**: Flagsmith Dashboard (`http://127.0.0.1:8080`) — open Project **DemoShop** → Environment **production**.
   - **Tab 3**: DemoShop Storefront (`http://127.0.0.1:8200/products`) — open with **Flagsmith Inspector** side drawer open.
4. **Local Services Check**:
   - Verify all services running: Flagsmith API (`:8000`), Flagsmith UI (`:8080`), DemoShop (`:8200`), FlagAtlas (`:8100`), Frontend (`:5173`), and Ollama (`:11434`).
   - Check **Start Here** setup checklist — all 8 indicators should be green.

---

## 🎬 3-Minute Master Walkthrough (180 Seconds)

### Segment 1: The Hook — Rogue Edit, Policy Auto-Revert & Loop Guard (0:00 – 0:30)
- **Visual**: Flagsmith OSS Dashboard (`:8080`) side-by-side with FlagAtlas **Policy Board** (`:5173`).
- **Action**:
  1. In Flagsmith, flip `payment_auth_required` in `production` to **OFF**.
  2. Switch to FlagAtlas: within ~1 second, show the violation toast appear: `"Policy Violation Detected: POL-001 (Production Payment Protection)"`.
  3. Point to the violation card: `Status: Auto-Reverted` via system actor `policy:POL-001`.
  4. Point to the **Loop Guard**: `Enforcements: 1/5` (prevents flapping if an external script fights the policy).
- **Spoken Lines (Voiceover)**:
  > *"Welcome to **FlagAtlas**, the security control plane for self-hosted Flagsmith. Feature flags are live production deployments operating without compiler checks or approval workflows. In open-source Flagsmith, anyone with dashboard access can flip a production switch.*
  >
  > *Watch: an operator turns off payment authentication in Flagsmith production. In under a second, FlagAtlas ingests the change, catches the policy violation, and safely auto-reverts the rogue edit through our Action Service, with an active Loop Guard preventing oscillation."*

---

### Segment 2: Flagsmith-on-Flagsmith Self-Gating (0:30 – 0:50)
- **Visual**: Flagsmith Dashboard (`:8080`) showing project **FlagAtlas Self-Flags**, then FlagAtlas navbar (`:5173`).
- **Action**:
  1. In Flagsmith, navigate to project **FlagAtlas Self-Flags** → environment **production**.
  2. Toggle `flagatlas_experiment_guard` to **OFF**.
  3. Switch to FlagAtlas: within ~5 seconds (background self-flag sync), watch the **Experiment Guard** tab smoothly disappear from the navbar with a subtle toast: `"Module flagatlas_experiment_guard disabled by Flagsmith"`.
  4. Toggle it back **ON** in Flagsmith; watch the tab reappear.
- **Spoken Lines (Voiceover)**:
  > *"FlagAtlas eats its own dog food: it is completely controlled by Flagsmith self-flags. Toggle `flagatlas_experiment_guard` off in Flagsmith, and the corresponding module dynamically disappears from our frontend in real time. Full self-gating powered by Flagsmith itself."*

---

### Segment 3: The Guarded Action Service & SHA-256 Ledger (0:50 – 1:20)
- **Visual**: FlagAtlas **Inventory** (`/inventory`), then **Change Timeline** (`/timeline`).
- **Action**:
  1. In Inventory, toggle `new_checkout_flow` in `staging`.
  2. The **Action Drawer** slides out. Walk through the 4 steps:
     - **Preview**: Shows JSON diff, database migration gatekeeper pass status, and SHA-256 `diff_hash` (`e3b0c44...`).
     - **Approve**: Operator signs off on the specific hash.
     - **Apply**: Action Service checks for drift (HTTP 409 guard) and applies the patch to Flagsmith.
     - **Safe Undo**: Single-click verified rollback.
  3. Switch to **Change Timeline** and click **Verify Ledger Chain**.
  4. Show the mathematical confirmation modal: *"All 280+ blocks intact, valid=True"*.
- **Spoken Lines (Voiceover)**:
  > *"Rule number one in FlagAtlas: **No direct writes to Flagsmith**. Every mutation must flow through our guarded Action Service: Preview, Approve exact diff hash, Apply with live drift check, and verified undo.*
  >
  > *Because open-source Flagsmith has no native audit log, FlagAtlas maintains an independent, append-only, SHA-256 hash-chained ledger. Watch as we click **Verify Ledger Chain** — every block from genesis to head is cryptographically proven in real time."*

---

### Segment 4: Attack Surface Graph (`@xyflow/react`) (1:20 – 1:45)
- **Visual**: FlagAtlas **Attack Surface** (`/attack`).
- **Action**:
  1. Display the 3-tier topological graph: Flags (cyan) → Source Files (indigo) → Exposed Endpoints (category-colored).
  2. Click on the red glowing node `endpoint:/admin/stats`.
  3. Notice how the graph automatically dims all unrelated nodes and traces the full path: `flag:admin_api_guard` → `demo-shop/app.py` → `endpoint:/admin/stats`.
  4. Show the **Evidence Inspector Side Panel**: shows AST code reference and live probe finding (`HTTP 200 OPEN (VULNERABLE)`).
- **Spoken Lines (Voiceover)**:
  > *"Next, our Attack Surface graph. Powered by our generic Python AST scanner and React Flow, this maps flags to files to endpoints.*
  >
  > *Clicking on `/admin/stats` dims the entire graph and traces the full attack path. Our live sandbox probe uncovered a critical **UI-Hidden but API-Open** flaw: even when the UI hides the admin dashboard button, the backend API endpoint remains completely open and unauthenticated."*

---

### Segment 5: 100% Local AI Copilot on RTX 3060 Ti (1:45 – 2:10)
- **Visual**: FlagAtlas **AI Copilot** (`/ai`).
- **Action**:
  1. Click prompt: *"What is the blast radius if payment_auth_required is disabled?"*.
  2. Show instant local response stream with badge: `Local LLM: qwen2.5:7b-instruct-q4_K_M (RTX 3060 Ti)`.
  3. Point to the clickable AST citation badge: `demo-shop/app.py:491`.
  4. Point out the AI proposal card: generates an Action Service preview, strictly enforcing read-only boundaries.
- **Spoken Lines (Voiceover)**:
  > *"For incident triage, FlagAtlas includes a 100% local AI copilot running entirely on our NVIDIA RTX 3060 Ti with zero external cloud calls.*
  >
  > *Every citation links to genuine code locations from AST scans — never hallucinated line numbers. The copilot explains risks and can propose an Action Service preview, but safety rules prevent the AI from ever directly modifying Flagsmith."*

---

### Segment 6: Unified Incident Replay & Error Spike Correlation (2:10 – 2:35)
- **Visual**: FlagAtlas **Incidents** (`/incidents` → Incident Replay tab).
- **Action**:
  1. Show the Recharts error volume area chart with vertical cyan flag-change reference markers.
  2. Hit **Play** on the scrubber: steps through time, showing the flag change marker directly precede the 500 error surge.
  3. Click top suspect flag: `payment_auth_required` (Confidence: 98%).
  4. Click **Propose Rollback in Action Service** → opens Action Drawer pre-filled with the inverse diff.
- **Spoken Lines (Voiceover)**:
  > *"When an outage occurs, our **Incident Replay** aligns production error spikes with flag modifications on a unified time axis. Scrubbing through the timeline, we clearly see a flag change directly preceding the payment error surge.*
  >
  > *FlagAtlas scores `payment_auth_required` with 98% confidence based on AST route matching and temporal proximity. One click on **Propose Rollback** opens the Action Service to restore safety."*

---

### Segment 7: Experiment Guard & Honest OSS Closing (2:35 – 3:00)
- **Visual**: FlagAtlas **Experiment Guard** (`/experiments`), then brief view of **Access Graph** (`/access`).
- **Action**:
  1. On `/experiments`: Show multivariate experiment cards with horizontal allocation bars.
  2. Highlight findings: `checkout_banner_experiment` variant weights sum to 80% (failing 100% check, `EXP001`), and sensitive audience traits (`salary`, `EXP003`).
  3. Switch to `/access`: Show honest disclosure badge: `last_used: null (OSS Limitation)`.
- **Spoken Lines (Voiceover)**:
  > *"Finally, built specifically for the hackathon: **Experiment Guard**. It audits multivariate experiments for incomplete percentage sums, unauthorized production tests on payment flags, and sensitive audience traits like salary.*
  >
  > *We believe in complete transparency: on our Access Graph, unexposed fields like API key `last_used` are honestly shown as null rather than invented.*
  >
  > *FlagAtlas equips self-hosted Flagsmith with a cryptographically audited, drift-guarded, and visually intelligent control plane. 100% free, local, and open-source. Thank you!"*

---

## ⚡ 90-Second Speed Cut (Quick Summary)

| Timestamp | Visual | Narration / Action |
|---|---|---|
| **0:00 – 0:25** | Flagsmith UI (`:8080`) → FlagAtlas `/policies` | Operator disables `payment_auth_required` directly in Flagsmith. FlagAtlas catches the violation in < 1s, auto-reverts it via Action Service, and displays Loop Guard counter. |
| **0:25 – 0:45** | Flagsmith Self-Flags → FlagAtlas Navbar | Toggle `flagatlas_experiment_guard` off in Flagsmith; watch the module dynamically disappear from the FlagAtlas navigation. Flagsmith self-gating in action. |
| **0:45 – 1:10** | FlagAtlas `/inventory` → Action Drawer → `/timeline` | The Action Service is the sole write path: Preview diff hash → Approve → Apply with drift check → Safe Undo. Switch to Change Timeline and click **Verify Ledger Chain** to prove SHA-256 block chain integrity. |
| **1:10 – 1:30** | FlagAtlas `/attack` → `/experiments` | Show Attack Surface 3-tier graph: click `/admin/stats` to trace UI-hidden / API-open flaw. Conclude on Experiment Guard showing 80% allocation bug and honest OSS limit badges. |

---

## 🎯 Post-Recording Sanity Check

1. Run `./scripts/demo_reset.ps1` to return the environment to baseline.
2. Confirm the video length is **under 3:00** (for master) or **under 1:30** (for speed cut).
3. Ensure audio is clear and free of background noise.
4. Upload to YouTube / Loom (unlisted) and paste the link into `docs/SUBMISSION_CHECKLIST.md` and Devpost!
