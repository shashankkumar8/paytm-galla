# Paytm Galla Autopilot - Production Adoption Blueprint (Zero-Licence, 6-Week Ship)

## 1. Why Paytm Can Adopt This Immediately (Exact Q2 FY27 Mapping)
- **Existing Hardware & Telemetry:** 1.64 Cr Soundbox/EDC storefronts (Rs. 7.1 Lakh Cr quarterly GMV, +26% YoY) already stream live settlement ticks into Paytm's Multi-Bank TPAP rails (`@pthdfc`, `@ptaxis`, `@ptsbi`, `@ptyes`, zero PPBL dependency).
- **Existing Settlement Rail:** Paytm for Business already runs 24x7 Instant Settlements and **Split Settlements** (`business.paytm.com/settlement`), allowing Flex-EDI variable deductions (5%-12% on normal days; 0% Slow-Day Shield on slow days) without building a new clearing rail.
- **Existing Lending Rail:** Connects directly into Paytm's capital-light partner NBFC/bank network and RBIH's **Unified Lending Interface (ULI)** (138 live lenders, 3.05 Cr Nov 2026 API calls, ~60% lower origination cost).
- **Direct Q3-Q4 FY27 Margin Protection:** Paytm disclosed rising DLG costs in Q3 FY27 upon resuming DLG (<5% limit) with its largest lending partner. Direct-to-supplier end-use disbursal + Slow-Day Flex-EDI + `-30%` macro cutoff control protects EBITDA directly.

## 2. Prototype-to-10k-TPS Production Swap Map
| Prototype Component (Runnable Locally) | Paytm Production Component |
| :--- | :--- |
| `cashflow_forecaster.py` + `galla_v3_bundle.joblib` | Nightly Spark/Flink feature pipeline -> Feature Store -> In-process ONNX/C++ scoring sidecar (`<5ms p99`) |
| `treasury_autopilot.py` (CADENCE + 6-Gate Mandate) | Kafka (`merchant.settlement.events`) -> Flink stateful counterparty cadence tracker -> Signed HSM Mandate Engine |
| `split_settlement_engine.py` | Existing Paytm Split Settlements API routing `(Merchant Bank, Partner RE Escrow)` atomically |
| `kfs_and_governance.py` (SQLite WAL + Ed25519 KFS PDF) | PostgreSQL + S3 Object Lock (WORM) + AWS KMS HSM Ed25519 signing + CIMS DLA registry |

## 3. 6-Week Integration Roadmap
- **Weeks 1-2 (Shadow Mode, 50,000 Stores):** Deploy CADENCE + TCP forecaster silently on Delhi NCR & Jaipur pharmacies, electronics dealers, and kiranas. Calibrate P10-P90 coverage (target 78%-83%) and measure real cash-cliff accuracy with zero UX change.
- **Weeks 3-4 (Partner RE & ULI Sandbox):** Wire 2 existing lending partners (HDFC Bank / Aditya Birla / Hero FinCorp) for Para 6 multi-lender KFS, Direct-to-Supplier NEFT/RTGS disbursal, NPCI Credit Line purpose-tagging (`MCC 5122/5045/5411/5137`), and 3-day cooling-off APIs.
- **Weeks 5-6 (Live A/B Pilot - 25k Treatment vs 25k Control):** Launch Morning Safe-to-Spend, Collect-Before-Credit, Hinglish WhatsApp/PDF Discount Hunter, and Opt-In Scoped Autopilot.
- **Hard Prove/Kill Gate:** Prove >=18% cash-cliff conversion with 90+ DPD Expected Loss strictly `<3.5%`; auto-revert to shadow if EL exceeds `4.2%` (hard 80 bps buffer under RBI's 5.0% DLG cap).
