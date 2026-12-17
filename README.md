# Paytm Galla Autopilot v9.0.0 (Paytm Hackathon Final)

**Merchant-First Treasury OS, Dual-Display AI Soundbox Munim & Closed-End Invoice Financing Engine**

> **Honest Prototype Boundary:** This repository is an independent fintech prototype and Paytm integration blueprint using synthetic merchant histories, sample GST invoices, and sandbox adapters (`SYNTHETIC_SANDBOX_SIMULATION`, `real_funds_moved: false`). No live Paytm production API, Soundbox fleet stream, lender sanction, bank settlement transfer, RBIH ULI call, or outbound WhatsApp send runs without partner credentials and explicit consent.

## What Makes v9.0.0 Judge-Ready

1. **Calm Merchant-First Main View + Judge / Risk Inspector Drawer (`Ctrl+Shift+J`):**
   - Shopkeepers see only three clear numbers: **Safe-to-Spend Today**, **Overdue Buyer Cash (0% First)**, and **Net Supplier Discount vs. Credit Cost**.
   - Judges open the slide-over **Judge / Risk Inspector** for full ML calibration stats (`TCP`, `ROC-AUC`, `KS`, `Brier`, `ECE`), all **8 deterministic policy gates (`G1-G8`)**, **Four-Truth Reconciliation**, **8-stage latency telemetry**, offline browser Web Crypto **Merkle proof verification**, and **One-Click Readiness Summary Exports (`.md` & `.json`)**.
2. **6-Preset Interactive Stress & Compliance Simulator (`POST /api/v1/v9/scenario/simulate`):**
   - `Normal Cycle`, `Festival Surge +40%`, `Monsoon / Bandh -35%`, `Buyer 7-Day Delay`, `Fake Cousin GSTIN` (`G7` Anti-Collusion hold), and `Revolving DLG Toggle` (`G8` RBI Digital Lending Directions 2025 prohibition).
3. **Dual-Display Hinglish AI Soundbox "Munim" Preview:**
   - Top ticker strip, front display, opt-in Hinglish/English voice script, `2/day` low-priority nudge cap, and explicit separation of **Payment Truth**, **Soundbox Alert Truth**, and **Bank Settlement Truth (`UTR` vs. Pending Batch)**.
4. **Relationship-Safe Buyer Reminder & "Zero-Debt Win" Receipt:**
   - Cadence-aware polite collection drafts requiring merchant approval (`real_message_sent: false`), paired with a **Zero-Debt Win** receipt whenever Galla avoids borrowing, shrinks debt via 0% recovery, or blocks a non-compliant/collusive drawdown.
5. **Preserved Deterministic Financial & Distributed Systems Core:**
   - Zero LLM calls on financial arithmetic, Mod-36 GSTIN checksums, SHA-256 invoice deduplication, 3-signal anti-collusion shield, RBI DLD 2025 closed-end vs. revolving DLG validation, DPDP consent vault, SQL-backed idempotency (`409` conflict guard), transactional outbox + worker, Redis `HybridCache` + fencing leases, 4-step compensating saga, 16-thread optimistic CAS race test, Prometheus `/metrics`, token-bucket `429` rate limiting, Meta Graph API `v27.0` HMAC, and Upstash QStash HS256 JWT verification.

## Verified Synthetic Calibration (`backend/models/calibration_report.json`)

- **14-Day Temporal Conformal Coverage:** `80.35%` (vs. `77.89%` raw quantile baseline across `15,000` chronological test rows)
- **Underwriting Ensemble (`35%` GBDT / `65%` Linear, cal-fold selected):** ROC-AUC `0.8794` | KS `0.5921` | Brier `0.1104` | ECE `0.0449` | Baseline Portfolio EL `2.04%` (`< 5.0%` guardrail)
- **Time-Consistent Pilot Gates:** Day-45 Pilot Gate `>= 18%` conversion & `7+ DPD EPD < 2.0%` (rollback `> 2.5%`); Day-120 Vintage Scale Gate `90+ DPD EL < 3.5%` (rollback `> 4.2%`).

## Quick Start (Windows PowerShell - Zero Docker Required)

Run `.erify_local.ps1` once to verify all 126 backend tests and the strict TypeScript + Vite build, or launch single-origin via `.un_production.ps1` (`http://127.0.0.1:8000`).

```powershell
# Terminal 1: Setup venv, run all 96 tests, boot FastAPI on :8000
Set-ExecutionPolicy -Scope Process Bypass
.\start_backend.ps1

# Terminal 2: Strict TypeScript + Vite build & dev server on :5173
.\start_frontend.ps1
```

## Verification Summary

6. **Cashflow-First Buyer Receivables Ledger, Versioned Actions & Partner Readiness PDF (Merged Best-Of):**
   - Strict buyer open-invoice CSV importer (`backend/app/receivable_ledger.py`, `OPEN` / `PART_PAID` / `PAID` / `DISPUTED`) with atomic snapshot replacement (`merchant_receivables`) and strict missing-opening-cash withholding (`cashflow_forecaster.py`).
   - Non-mutating Day-1..14 recovery what-if simulator (`backend/app/cashflow_product.py` + `CashflowPlanPage.tsx`), optimistic-versioned follow-up action queue (`cashflow_actions`, `cashflow_action_events`), and downloadable source-labelled **Partner Readiness Brief PDF** (`backend/app/partner_packet.py`, `GET /api/v1/galla/partner-readiness/{merchant_id}.pdf`).

## Verification Summary

- **126 automated tests across 6 suites:** `test_paytm_galla_v3.py` (58) + `test_v7_apex_guards.py` (10) + `test_cashflow_v8.py` (11) + `test_v8_pipeline_and_fixes.py` (14) + `test_v9_hackathon_final.py` (16) + `test_v9_ground_truth.py` (17).
- **69 FastAPI API/WS/Metrics routes** (including `/api/v1/galla/receivables/{merchant_id}/upload`, `/api/v1/galla/cashflow-plan/{merchant_id}`, `/api/v1/galla/partner-readiness/{merchant_id}.pdf`, `/api/v1/galla/actions`, `/api/v1/v9/scenarios`, `/api/v1/v9/scenario/simulate`, `/api/v1/v9/readiness-export`).
