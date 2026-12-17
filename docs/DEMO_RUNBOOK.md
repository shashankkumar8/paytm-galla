# Paytm Galla Autopilot v9.0.0 - 3-Minute Live Pitch Runbook

## Opening Positioning Line
**"Galla is a recovery-first merchant treasury engine whose first instinct is not to lend to you."**

## Pre-Flight Check (5 Minutes Before Pitch)
1. Run `.\verify_local.ps1` once before heading to the venue to confirm **126/126** pytest tests and `npm run build` pass.
2. Start backend (`.\start_backend.ps1` -> `http://127.0.0.1:8000`) and frontend (`.\start_frontend.ps1` -> `http://localhost:5173`), or single-origin `.\run_production.ps1` (`http://127.0.0.1:8000`).
3. Confirm top bar displays **API CONNECTED** and merchant `M0000` (*Sharma Medicos*) is selected.

## Core 3-Minute Two-Screen Walkthrough (Zero Tab-Hopping)

### Screen 1: `Overview` (0:00 - 2:00)
1. **0:00 - 0:25 | The Hook & 3 Merchant KPIs:** Point to **Safe-to-Spend Today**, **Overdue Buyer Cash (0% First)**, and **Net Supplier Discount vs. Credit Cost**. Tie directly to Paytm Q2 FY27 (**Rs.912 Cr** Financial Services +49% YoY, **1.64 Cr** Soundboxes, and rising Q3 FY27 DLG costs).
2. **0:25 - 1:05 | 6-Preset Live Stress Simulator (`ScenarioSimulatorBar`):**
   - Click **Monsoon / Bandh -35%** -> show Slow-Day Shield engaging (`Rs.0` sweep, `Rs.0` bounce penalty).
   - Click **Fake Cousin GSTIN** -> show `G7` Anti-Collusion Shield blocking a brand-new shell supplier with 0 payout history (`ABORTED_ANTI_COLLUSION_REVIEW`) and minting a **Zero-Debt Win** receipt.
   - Click **Revolving DLG** -> show `G8` hard-blocking 5% DLG on a revolving credit line under RBI Digital Lending Directions 2025 (`ABORTED_REVOLVING_DLG_PROHIBITED`).
   - Return to **Normal Cycle**.
3. **1:05 - 1:35 | Dual-Display AI Soundbox Munim & Relationship-Safe Reminder:** Toggle **Hinglish / English** in the topbar, point to the **Cash-Balance Illusion Bar**, the `2/day` low-priority nudge cap, the **3-Truth Separation Strip** (Payment Truth, Soundbox Alert Truth, Bank UTR vs. Pending Batch), and the cadence-respecting buyer reminder draft (`requires_merchant_approval: true`, `real_message_sent: false`).
4. **1:35 - 2:00 | Judge / Risk Inspector (`Ctrl+Shift+J`):** Slide open the drawer to show verified calibration (`80.35%` TCP, `0.8794` AUC, `2.04%` EL, cal-selected `35%` GBDT / `65%` Linear blend), all **8 policy gates (`G1-G8`)**, click **Verify Merkle Offline** (browser Web Crypto), and point to **Download .md / .json** and **Partner Brief PDF**.

### Screen 2: `Supplier bills` (2:00 - 2:45)
1. Click **Load demo pharmacy invoice** (`01_metro_pharma_gst_invoice.pdf`, Rs.1,69,176, 2% discount = Rs.3,383.52, Mod-36 GSTIN OK, SHA-256 unique).
2. Walk the exact rupee math: on the full Rs.66,811.77 gap (14d @ 15.64% + 0.35% fee), cost is **Rs.634.64** (`24.77%` APR) -> **+Rs.2,748.88** net benefit; after Rs.38,000 buyer recovery, residual principal drops to **Rs.28,811.77** -> cost falls to **Rs.273.68** -> **+Rs.3,109.84** net benefit.
3. Click **Create sandbox supplier instruction** -> click **Download KFS Preview PDF** to open the live Ed25519-signed PDF.

### Closing Pilot Gate (2:45 - 3:00)
- **Days 1-14:** Read-only Shadow Mode on consented NCR/Jaipur Soundbox storefronts.
- **Day-45 Pilot Gate (Observable):** `>= 18%` recovery/discount conversion AND **`7+ DPD Early Payment Default (EPD) < 2.0%`** (rollback `> 2.5%`).
- **Day-120 Vintage Scale Gate:** **`90+ DPD Expected Loss < 3.5%`** (rollback `> 4.2%`, 80 bps buffer under RBI's 5% closed-end DLG cap).

## Q&A Knockout Screens (Open ONLY When Asked)
- **"Why won't small shops revert to cash over GST/MDR or freezes?"** -> `Risk & governance` -> **Stage 0 Pre-Underwriting Hygiene** (Commingled UPI Cleaner stripping Rs.12.50L noise, IT Act 2025 Section 58 slider at 5% cash cliff, and Hold/Cyber Lien + 72h Release Pack + counterfeit speaker spoof toggle).
- **"How do you separate buyer receivables from bank cash?"** -> `Cashflow plan` -> upload `sample_buyer_receivables.csv` (`OPEN`/`PART_PAID`/`DISPUTED`/`PAID`), run non-mutating Day 1-14 recovery what-if, create optimistic-versioned follow-up action.
- **"How do you prevent double-spend, timeouts, or N+1 latency at Paytm scale?"** -> `Engineering` -> trigger **Step-3 Bank Timeout** (Saga `C2 -> C1` rollback), **16-Thread Race Drill** (1 winner / 15 `409` conflicts), **N+1 Benchmark** (`51 -> 1` indexed SQL join), Meta `v27.0` HMAC & QStash HS256 JWT.
