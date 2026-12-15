# Paytm Galla Autopilot ("Galla Surakshit, Dukaan Aage")

**Internal Q1 2027 RFC Prototype (v5.0)**

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-002970?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Quantile GBDT + TCP](https://img.shields.io/badge/ML-Quantile%20GBDT%20%2B%20TCP-0284C7?style=flat-square)](docs/ARCHITECTURE.md)
[![React 18](https://img.shields.io/badge/React-18-00BAF2?style=flat-square&logo=react&logoColor=white)](frontend/)
[![TypeScript Strict](https://img.shields.io/badge/TypeScript-Strict-3178C6?style=flat-square&logo=typescript&logoColor=white)](frontend/tsconfig.json)
[![Pytest 62 Passed](https://img.shields.io/badge/Pytest-62%20Passed-065F46?style=flat-square&logo=pytest&logoColor=white)](backend/tests/)
[![Ed25519 + WAL + Saga](https://img.shields.io/badge/Integrity-Ed25519%20%2B%20WAL%20%2B%20Saga-002970?style=flat-square)](backend/app/kfs_and_governance.py)
[![Paytm Light #00BAF2](https://img.shields.io/badge/UI-Paytm%20Light%20%2300BAF2-00BAF2?style=flat-square)](frontend/src/App.tsx)

Paytm Galla Autopilot is a **cryptographically scoped autonomous merchant treasury, counterparty cash-cliff shield, and split-settlement working-capital engine** built to attach directly inside Paytm for Business, Paytm's **1.64 Cr Soundbox/EDC storefronts**, and Paytm's multi-bank settlement rails (`@pthdfc`, `@ptaxis`, `@ptsbi`, `@ptyes`; zero PPBL dependency). Grounded in **RBI Digital Lending Directions, 2025 (`RBI/2025-26/36`)** (Para 6 unbiased multi-lender KFS, Direct-to-Supplier end-use disbursal, 3-day penalty-free cooling-off, Para 17 CIMS DLA, Para 23 & 26 `<5%` Frozen DLG Sets), **NPCI UPI MDR Framework (effective Oct 15, 2026: `0.4%` > Rs.2,000 capped at Rs.300)**, **NPCI Credit Line on UPI Purpose-Tagging (Sept 18, 2026 Sec 26.8)**, **RBIH Unified Lending Interface (ULI - 138 live lenders)**, and **DPDP Rules 2025**, it unlocks Paytm's ~95% non-borrowing merchant base while neutralizing rigid-EDI distress, silent B2B buyer churn, double-financing attacks, and macro-shock DLG breaches.

> **Honest Runtime Boundary:** This repository is a **100% local, offline RFC prototype**. Forecasting intervals and PD underwriting metrics are calibrated chronologically on a **synthetic 600-merchant x 180-day panel (108,000 merchant-days)** (`day_idx < 130` train / `130..154` conformal calibration / `155..179` out-of-time test); there are **no live connections** to Paytm production settlement switches, partner NBFC disbursal APIs, RBIH ULI gateway, or Meta production tokens unless `META_WA_ACCESS_TOKEN` is supplied. Ephemeral Ed25519 signing keys are generated in-memory per boot, and production rollout requires a 14-day Shadow Mode calibration on 50,000 Soundbox stores.

---

## Local Runtime & Verification Matrix

| Surface / Endpoint | Local URL | Purpose | Verification Source |
| --- | --- | --- | --- |
| Merchant & Systems UI | `http://localhost:5173` | Authentic `Paytm for Business | galla` 5-tab React + Tailwind v3 SPA (`Ctrl+Shift+S` Presenter Sandbox Drawer) | `npm run build` (`tsc && vite build`) |
| FastAPI Production Server | `http://127.0.0.1:8000` | Unified server (serves compiled `frontend/dist` SPA in production + 44 REST / SSE / WebSocket / Prometheus endpoints) | `pytest -v` (`62 passed`) |
| Nginx API Gateway (Docker) | `http://localhost:8080` | `least_conn` load balancer across `galla-api-1`/`2`, token-bucket rate limiter (`100r/s`), WS upgrade & unbuffered SSE | `docker-compose.yml` + `api_gateway.conf` |
| Interactive OpenAPI Docs | `http://127.0.0.1:8000/docs` | Swagger UI for all 44 backend endpoints | FastAPI OpenAPI schema |
| Health, Readiness & Metrics | `/api/v1/health`, `/api/v1/ready`, `/metrics` | Verifies `<200ms` cached joblib load, SQLite WAL chain integrity, leader state, and Prometheus scrape metrics | `test_api_e2e_contracts.py` |

---

## Architecture Diagrams

### 1. End-to-End 4-Stage Autonomous Treasury & Credit Pipeline

```mermaid
flowchart LR
    SB["Soundbox Multi-Bank Inflows<br/>@pthdfc / @ptaxis / @ptsbi / @ptyes"] --> CAD["Stage 1: CADENCE Stream Monitor<br/>Counterparty Absence + Collect-Before-Credit (0% UPI)"]
    DOC["Raw Artifacts<br/>GST PDF / Hinglish WhatsApp / Shop CSV"] --> FOR["Stage 1B: Deterministic Forensics<br/>Mod-36 GSTIN Checksum + SHA-256 Dedup"]
    CAD --> ML["Stage 2: Calibrated ML Core (<1.4ms p99, 0 LLM)<br/>Quantile GBDT + TCP 14-Day Cliff + Single-Thread Platt PD"]
    FOR --> ML
    ML --> AUTO["Stage 3: 6-Gate Ed25519 Scoped Autopilot (SSE)<br/>Allowlist + Mod-36 + Dedup + DLG<4.5% + Para 6 RE + Net Profit"]
    AUTO -->|"Passes All 6 Gates"| SAGA["4-Step Compensating Disbursal Saga<br/>Optimistic CAS + Fencing Lock + Direct-to-Supplier + KFS PDF"]
    AUTO -->|"Any Invariant Fails"| ABT["Autonomous Guarded Abort<br/>Zero Funds Moved + Audited in Merkle WAL"]
    SAGA --> SPLIT["Stage 4: Paytm Split Settlements<br/>8% Normal Day | 0% Monsoon Slow-Day Shield (Rs.0 Penalty)"]
```

### 2. 6-Gate Scoped Autopilot & Compensating Saga State Diagram

```mermaid
stateDiagram-v2
    [*] --> IngestArtifact: GST PDF / WhatsApp Bill / Counterparty Tick
    IngestArtifact --> GateCheck: G1 Allowlist -> G2 Mod-36 -> G3 SHA-256 -> G4 DLG<4.5% -> G5 RE Cap -> G6 Net Profit
    GateCheck --> AUTONOMOUS_ABORT: Any Gate Fails (Duplicate, Bad GSTIN, Low Discount, DLG)
    GateCheck --> S1_ReserveLimit: All 6 Gates Pass (Acquire Fencing Lock + Optimistic CAS)
    S1_ReserveLimit --> S2_LockDLG: Limit Reserved
    S2_LockDLG --> S3_DirectSupplierPay: 5% Para 23 DLG Headroom Locked
    S3_DirectSupplierPay --> S4_CommitKFS: Partner RE Direct NEFT/RTGS Succeeded
    S3_DirectSupplierPay --> C2_ReleaseDLG: Bank Timeout / HTTP 504 Fault
    C2_ReleaseDLG --> C1_RefundLimit: DLG Headroom Released
    C1_RefundLimit --> [*]: SAGA_COMPENSATED_CLEAN_ROLLBACK (Zero Balance Leak)
    S4_CommitKFS --> [*]: Ed25519 KFS PDF Minted + Merkle Anchored
```

### 3. Cryptographic Integrity, Database Topology & Webhook Boundary

```mermaid
flowchart LR
    GW["Nginx API Gateway<br/>least_conn LB + 100r/s RL"] --> API["FastAPI Nodes (galla-api-1 / 2)<br/>TTL+LRU Cache + 3-State Circuit Breakers"]
    API -->|"CP Writes (CAS + FOR UPDATE)"| PG1["Postgres Primary / SQLite WAL<br/>4-Shard Hash + Monthly Range Partitions"]
    PG1 -->|"Async Replication"| PG2["Read Replicas (AP)<br/>Composite B-Tree Index (51 -> 1 N+1 Fix)"]
    API -->|"HMAC-SHA256 Verified"| WH["Meta Graph API v26.0 & QStash<br/>X-Hub-Signature-256 + Exponential Backoff + DLQ"]
    API --> WAL["GallaAuditMerkleLedger<br/>SHA-256 Hash Chain + Binary Merkle Tree"]
    WAL --> VER["Offline Browser Verifier<br/>Web Crypto API SHA-256 O(log N) Proof + Ed25519 KFS PDF"]
```

---

## End-to-End Execution Flow (v5.0 Autonomous Backend & Distributed Core)

```text
Soundbox Multi-Bank Settlement Stream + Supplier GST PDF / Hinglish WhatsApp / Custom CSV
  |
  +-> [STAGE 0: GATEWAY, OBSERVABILITY & DETERMINISTIC FORENSICS (0 to 2 ms)]
  |     |-- Nginx API Gateway (least_conn LB, 100 rps token bucket) + X-Request-ID / Security Headers
  |     |-- Official Indian GSTIN Mod-36 15th-char Checksum + Canonical SHA-256 Duplicate Guard
  |     +-- X-Idempotency-Key SHA-256 payload guard (replays exact retries; HTTP 409 on mutation)
  |
  +-> [STAGE 1: CADENCE COUNTERPARTY MONITOR & COLLECT-BEFORE-CREDIT]
  |     |-- Independent (merchant <-> counterparty, direction) recurrence & absence model
  |     +-- Detects overdue B2B buyer (e.g. City Clinic 5d late on Rs.38k, P_churn=0.88)
  |           -> Sends 1-tap Verified Paytm UPI Link / Meta v26.0 WhatsApp Utility Template (0% interest!)
  |
  +-> [STAGE 2: CALIBRATED ML ENGINE (p99 = 1.305 ms, ZERO LLM CALLS)]
  |     |-- Quantile GBDT (P10/P50/P90) + Temporal Conformal Prediction (80.35% out-of-time coverage)
  |     |-- Cold-Start Guard (<28-day stores auto-apply 10% P10 haircut + 50% credit limit cap)
  |     `-- Single-Thread Platt-Calibrated GBDT + Linear Anchor (0.8684 AUC, 0.6126 KS, exact attributions)
  |
  +-> [STAGE 3: 6-GATE SCOPED AUTOPILOT & 4-STEP COMPENSATING DISBURSAL SAGA]
  |     |-- Merchant signs 1 Ed25519 Scoped Mandate (GSTIN allowlist, cap, min profit floor, DLG<4.5%)
  |     |-- NPCI Credit Line Purpose-Tagging (MCC 5122/5045/5411/5137 OK; 7995 Gaming/Personal BLOCKED)
  |     |-- RBIH ULI Origination Packet (138 live lenders, ~60% lower cost) + RBI Para 6 Multi-Lender KFS
  |     `-- 4-Step Saga (Fencing Lock + Optimistic CAS -> Lock DLG -> Direct-to-Supplier Pay -> KFS PDF)
  |           * Bank timeout at S3 automatically triggers C2 Release DLG -> C1 Refund Limit (0 leak!)
  |
  +-> [STAGE 4: PAYTM MULTI-BANK SPLIT SETTLEMENTS & MDR 4.35x ARBITRAGE]
  |     |-- Normal Day (>=45% P10 floor): atomic split (8% Partner RE Escrow / 92% Merchant Bank)
  |     |-- Monsoon / Bandh Slow Day (<45% P10 floor): 100% Merchant Bank / Rs.0 Sweep / Rs.0 Penalty
  |     `-- NPCI Oct 15, 2026 MDR Arbitrage: Rs.1,400/mo 0.4% MDR -> +Rs.2,02,900 limit -> 4.35x discount ROI
  |
  +-> [STAGE 5: CRYPTOGRAPHIC AUDIT, LEADER CRON & RBI PARA 23 GOVERNANCE]
        |-- SQLite WAL SHA-256 Hash Chain + Binary Merkle Tree (offline browser Web Crypto O(log N) proof)
        |-- Downloadable Ed25519-Signed RBI KFS Binary PDF + 3-Day Penalty-Free Cooling-Off Exit
        +-- Lease-Elected Singleton Cron Jobs + Para 23 Frozen DLG Tracker (<5% cap, -30% shock EL=4.47%)
```

### Stage-by-Stage Engineering Mechanics & OpenMP Tail-Latency Fix

1. **Single-Thread Tail-Latency Optimization (`underwriting_optimizer.py`)**: Standard scikit-learn `HistGradientBoostingClassifier._raw_predict()` triggers an OpenMP thread-pool barrier even on single-row inference (`p99 = 191.2 ms`). Calling `TreePredictor.predict(..., n_threads=1)` directly with cached NumPy standardization vectors eliminated the barrier completely, reducing 500-request isolated latency to **`p50 = 0.701 ms`, `p95 = 0.939 ms`, `p99 = 1.305 ms` (`1,348.4 RPS`)** with `zero_state_pollution: true`.
2. **Concurrency, Distributed Locks & Compensating Sagas (`saga_and_locks.py`)**: `CreditAccountConcurrencyStore` pairs Optimistic CAS (`WHERE version = ?`) with Pessimistic locking (`BEGIN IMMEDIATE` / PostgreSQL `SELECT ... FOR UPDATE`) and monotonic fencing tokens (`DistributedLockManager`). Under a 16-thread synchronized race drill on a Rs.1,00,000 limit drawing Rs.80,000 each, exactly **1 thread wins**, **15 receive Optimistic 409 Conflicts**, and double-spend is **0**. On Step-3 bank failure, `DisbursalSagaOrchestrator` executes reverse compensations (`C2 -> C1`) with `zero_balance_leak: true`.
3. **Database Optimization & Resilience (`db_architecture.py`, `resilience_and_messaging.py`)**: Live Primary/Replica benchmark reduces an N+1 query loop from **51 SQL queries down to 1 indexed batch JOIN** verified via `EXPLAIN QUERY PLAN` (`SEARCH settlements_fact USING INDEX idx_settlements_merchant_date (merchant_id=?)`), backed by `TTLLRUCache`, 3-state `CircuitBreaker`, exponential backoff, `EventBus`, and `DurableMessageQueueWithDLQ` with live DLQ republishing.

---

## Verified Synthetic Calibration & Adversarial Test Results

All metrics below were measured live by running `python scripts\train_galla_models.py` (600 merchants x 180 days = 108,000 merchant-days) and verified via `pytest -v`.

| Metric / Check | Observed Value | Target / Invariant | Verification Method |
| --- | --- | --- | --- |
| Out-of-Time TCP Interval Coverage (`15,000` test rows) | `80.35%` (vs. `77.89%` raw) | `80.0%` finite-sample conformal target (`alpha = 0.20`) | `train_galla_models.py` + `test_06` |
| Underwriting ROC-AUC (Blended GBDT + Linear) | `0.8684` (GBDT `0.8243` / Lin `0.8913`) | Calibrated non-linear + stable log-odds benchmark | `train_galla_models.py` + `test_08` |
| KS-Statistic / Brier Score / ECE | `0.6126` / `0.1158` / `0.0490` | `KS >= 0.50`, `Brier < 0.16`, `ECE < 0.08` | `train_galla_models.py` + `test_08` |
| Baseline Portfolio Expected Loss vs. RBI Cap | `2.23%` (down from `12.00%` unfiltered) | Strictly `< 5.0%` RBI Para 23 DLG cap | `train_galla_models.py` + `test_08` |
| Live `-30%` Demand Shock + `+15%` Inflation Stress Test | Galla `4.47%` EL vs. Naive `7.55%` Breach | Autonomous PD cutoff tightening holds EL `< 5.0%` | `backtest_engine.py` + `test_15` |
| NPCI Oct 2026 `0.4%` MDR Arbitrage (`Rs.3.5L/mo` GMV) | `Rs.1,400` MDR -> `+Rs.2,02,900` Limit -> `4.35x` ROI | Net monthly merchant profit `+Rs.2,120.87` | `underwriting_optimizer.py` + `test_14` |
| Single-Thread 500-Request Isolated Benchmark | `p50=0.701ms`, `p95=0.939ms`, `p99=1.305ms` (`1,348.4 RPS`) | `p99 < 15 ms`, `zero_state_pollution: true` | `stress_benchmark.py` + `test_37` |
| 16-Thread Optimistic CAS Race Condition Drill | `1` Winner / `15` 409 Conflicts / `Rs.20,000` Final | Zero double-spend under synchronized contention | `saga_and_locks.py` + `test_43` |
| Live N+1 Query vs. Indexed Batch JOIN (`EXPLAIN`) | `51 -> 1` SQL queries (`idx_settlements_merchant_date`) | Exact result parity + composite B-Tree index scan | `db_architecture.py` + `test_47` |
| Full Automated & E2E Contract Suite | `62 passed` (`0 failed`) | 52 unit/adversarial (`test_paytm_galla_v3.py`) + 10 FastAPI E2E contracts (`test_api_e2e_contracts.py`) | `pytest -v` |
| Frontend TypeScript + Vite Production Build | Exit code `0` | Zero TypeScript, Vite, or Tailwind v3 errors | `npm run build` |

---

## Five-Workspace Fintech Product Architecture

The frontend (`frontend/src/App.tsx`, wrapped in `ErrorBoundary` with zero demo bars, zero external CDN fonts, and zero auto-TTS) separates merchant workflows from risk and distributed systems verification cleanly across 5 focused workspaces:

| Tab / Workspace | Components | Responsibility & Capabilities |
| --- | --- | --- |
| **1. Overview & Autopilot** | `App.tsx`, `AutopilotDaemonPanel.tsx`, `PaytmGallaLogo.tsx` | Opening Soundbox cash, daily *Aaj Ka Safe-to-Spend*, AI Soundbox Hinglish brief, **Collect-Before-Credit** 0% UPI recovery banner, live interactive **Ed25519 Scoped Treasury Mandate editor** (Re-Sign Mandate live), **CADENCE** counterparty stream table, and live FastAPI **SSE Autonomous Execution Trace** with clickable autonomously minted KFS PDFs. |
| **2. Supplier Bills & Credit** | `App.tsx`, `CashflowFanChart.tsx` | Real Indian GST PDF dropzone + multi-invoice stacking + SHA-256 duplicate replay attack test, Hinglish WhatsApp bill live parser (live Mod-36 GSTIN tamper test), custom shop CSV upload (18-day cold-start cap), offline SVG **14-Day Temporal Conformal Fan Chart**, unbiased **RBI Para 6 Multi-Lender KFS Marketplace**, Direct-to-Supplier disbursal (`X-Idempotency-Key`), binary **Ed25519 RBI KFS PDF** download, 3-day penalty-free **Cooling-Off Exit**, and **Flex-EDI Slow-Day Shield** comparison table. |
| **3. Split Settlement & MDR** | `SplitSettlementAndMdrPanel.tsx` | Live **Paytm Multi-Bank Split Settlements** simulator (`@pthdfc/@ptaxis/@ptsbi/@ptyes`) with Monsoon Slow-Day `Rs.0` throttle toggle, **NPCI Oct 15, 2026 0.4% MDR-to-Credit Arbitrage** slider (`4.35x` ROI), **NPCI Credit Line Purpose-Tagging** MCC validator (`5122/5411` approved vs `7995` blocked), and standardized **RBIH ULI Origination Packet**. |
| **4. Risk & DLG Lab** | `App.tsx`, `merkleVerify.ts` | **Paytm Q2 FY27 Boardroom P&L Rollup Calculator**, 108,000 merchant-day backtest scorecard, **RBI Para 23 Frozen DLG Set Tracker** + Ed25519-signed monthly disclosure JSON download, live **`-30%` Macro Shock Sliders**, exact additive PD attributions, **5 Live Adversarial Fault-Injection Drills**, **500-Req Isolated Benchmark**, and **100% Offline Browser Web Crypto `O(log N)` Merkle Verifier**. |
| **5. Systems & Infra** | `SystemsArchitectureLab.tsx` | Live bidirectional **WebSocket Telemetry** badge (`/ws/galla/telemetry`), **Leader Election** & CAP profile strip, consistent-hash shard & monthly partition readout, **4-Step Disbursal Saga** bank-timeout rollback runner, **16-Thread Concurrent Race Drill**, live **N+1 vs Indexed Batch `EXPLAIN`** benchmark, **Circuit Breaker + QStash DLQ** trip & republish runner, **Meta Graph API v26.0 WhatsApp Utility Template** dispatcher, HMAC-SHA256 valid/tampered verifier, and **Leader-Elected Cron** trigger. |

---

## Research & Regulatory Grounding (Zero LLM Wrapper Architecture)

1. **CADENCE Counterparty-Level Recurrence & Absence Forecasting (`treasury_autopilot.py`)**: Grounded in *CADENCE* (`arXiv:2610.38084v1`, Oct 27, 2026); models each `(merchant <-> counterparty, direction)` stream independently to compute calendar-aware inter-arrival cadence and explicit missing-payment probability (`P_absent`), catching overdue B2B buyers before cash runs dry.
2. **Temporal Conformal Prediction for Cash-Flow Cliffs (`cashflow_forecaster.py`)**: Grounded in *Temporal Conformal Prediction* (`arXiv:2507.05470v1`); calibrates Quantile `HistGradientBoostingRegressor` (`P10/P50/P90`) chronologically via signed calibration residuals to achieve `80.35%` out-of-time coverage across 15,000 test merchant-days.
3. **Bounded Agentic Commerce & Scoped Treasury Mandates (`treasury_autopilot.py`)**: Modeled after Stripe Shared Payment Tokens (2026) and AP2 / ERC-8183 guarded state machines (`arXiv:2604.15367v2`); executes autonomous direct-to-supplier settlements strictly inside Ed25519-signed allowlist, spend, net-profit, and DLG ceilings.
4. **RBI Digital Lending Directions, 2025 (`RBI/2025-26/36`) (`underwriting_optimizer.py`, `kfs_and_governance.py`)**: Enforces Para 6 unbiased multi-lender KFS display sorted by all-in APR, Direct-to-Supplier end-use disbursal (zero LSP pool), 3-day penalty-free Cooling-Off exits, Para 17 CIMS DLA registration, and Para 23 & 26 Frozen DLG Sets (`<5%` cap, 120-day invocation SLA, monthly disclosure within 7 working days).
5. **NPCI Oct 15, 2026 UPI MDR & Sept 18, 2026 Credit Line Purpose-Tagging (`split_settlement_engine.py`, `underwriting_optimizer.py`)**: Models exact `0.4%` P2M MDR above Rs.2,000 capped at Rs.300 (0% `<= Rs.2,000` and P2PM `<= Rs.1L/mo`) and enforces NPCI Consolidated Circular Sec 26.8 purpose-locked wholesale MCCs (`5122/5045/5411/5137` approved; `7995` blocked).
6. **RBIH Unified Lending Interface (ULI) Adapter (`split_settlement_engine.py`)**: Emits standardized pseudonymized origination packets aligned with RBIH ULI's live gateway (138 live lenders, 3.05 Cr Nov 2026 API calls, ~60% lower origination cost).
7. **Binary SHA-256 Merkle Inclusion Proofs & DPDP Localization (`kfs_and_governance.py`, `merkleVerify.ts`)**: Anchors all events into a thread-locked SQLite WAL SHA-256 chain + binary Merkle tree verifiable offline in browser Web Crypto, paired with India-localized DPDP consent receipts and raw PDF erasure separating ephemeral uploads from statutory financial hashes.

---

## Cryptographic, Concurrency & Compliance Contracts

1. **Official Indian GSTIN Mod-36 Checksum & SHA-256 Deduplication (`backend/app/invoice_parser.py`)**: Computes the exact 15th-character GSTN Mod-36 check digit (`compute_gstin_checksum_char()`) and hashes canonical `GSTIN|InvoiceNo|Amount` in SHA-256 (`InvoiceDeduplicator`) to reject tampered bills and double-financing replays deterministically with zero LLM calls.
2. **Asymmetric Ed25519 Signed KFS PDFs & Scoped Mandates (`backend/app/kfs_and_governance.py`)**: Signs canonical UTF-8 JSON (`sort_keys=True, separators=(",", ":"), ensure_ascii=False`) using Ed25519 and embeds SHA-256 hash, public key, signature, Merkle root, and a scannable verification QR directly inside downloadable ReportLab RBI Standardized KFS PDFs.
3. **Constant-Time HMAC-SHA256 Webhooks (`backend/app/webhooks_qstash_meta.py`)**: Validates inbound Meta WhatsApp Cloud API `X-Hub-Signature-256` (`Graph API v26.0`) and Upstash QStash `Upstash-Signature` headers via `hmac.compare_digest()`, returning HTTP `401` on any 1-byte body tamper.
4. **Thread-Safe SQLite WAL + Optimistic/Pessimistic Concurrency (`kfs_and_governance.py`, `saga_and_locks.py`)**: Serializes ledger and balance mutations under `threading.Lock()` + `PRAGMA journal_mode=WAL; busy_timeout=5000;` + `BEGIN IMMEDIATE;`, proving 0 corruption across 24-thread WAL writes and 0 double-spend across 16-thread credit races.

---

## Prototype-to-Paytm Production Swap Contract

| Capability | Local RFC Prototype Implementation | Paytm Production Integration Target |
| --- | --- | --- |
| Cash-Flow & PD Scoring | Cached `galla_v3_bundle.joblib` + single-thread `TreePredictor` (`1.305 ms p99`) | Nightly Spark/Flink feature pipeline -> Feature Store -> In-process ONNX/C++ scoring sidecar (`<5ms p99`) |
| Counterparty & Mandate Engine | `treasury_autopilot.py` (`CADENCE` + 6-Gate Ed25519 SSE state machine) | Kafka (`merchant.settlement.events`) -> Flink stateful cadence tracker -> AWS KMS / HSM Signed Mandate Engine |
| Split Settlements & Flex-EDI | `split_settlement_engine.py` (`@pthdfc/@ptaxis/@ptsbi/@ptyes`) | Native Paytm Split Settlements API (`business.paytm.com/settlement`) routing `(Merchant Bank, Partner RE Escrow)` atomically |
| Lending Origination | `build_uli_origination_packet()` + 3 Partner RE KFS marketplace | Live RBIH ULI API gateway + HDFC Bank / Aditya Birla Finance / Hero FinCorp Direct-to-Supplier NEFT/RTGS |
| Database & Locks | `db_architecture.py` (Primary/Replica pools, 4-shard hash, B-Tree index) + `DistributedLockManager` | PostgreSQL 16 (`infra/postgres/01_schema_partitioning_indexes.sql`) + PgBouncer + Redis Cluster `SET NX PX` fencing locks |
| Audit & Notifications | SQLite WAL Merkle Tree + `DurableMessageQueueWithDLQ` + Meta v26.0 / QStash adapter | S3 Object Lock (WORM) + Upstash QStash / Kafka DLQ + Meta WhatsApp Cloud API production business account |

---

## Windows PowerShell Quick Start

### Terminal 1: Setup Virtualenv, Run All 62 Tests, Start Backend (`<200ms` Cached Boot)

```powershell
.\run_backend.ps1
```

*(Starts Uvicorn on `http://127.0.0.1:8000` with `--reload --reload-dir app`.)*

### Terminal 2: Install Node Dependencies & Start Local UI

```powershell
.\run_frontend.ps1
```

*(Opens Vite dev server on `http://localhost:5173`.)*

### Optional Terminal 3: Standalone 500-Request Single-Thread Stress Benchmark

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python scripts\stress_benchmark.py
```

### Unified Production, Docker Compose & Render Deployment

* **Single-Origin Local Production Build (`run_production.ps1`)**: Compiles `frontend/dist`, verifies all `62` pytest cases, and launches FastAPI serving both the compiled React SPA and all `/api/*`, `/ws/*`, and `/metrics` endpoints on `http://127.0.0.1:8000`.
* **Full Distributed Stack (`docker compose up --build`)**: Boots Nginx API Gateway (`:8080`, `least_conn` LB) + `galla-api-1` + `galla-api-2` + PostgreSQL 16 Primary (initialized with declarative monthly range partitioning & composite B-Tree index) + PostgreSQL Replica + Redis 7.
* **Kubernetes & CI/CD**: `infra/k8s/deployment-service-hpa.yaml` (Deployment + ClusterIP DNS Service Discovery + HPA 3->20 pods + Monthly RBI Para 23 DLG CronJob) and `.github/workflows/ci.yml` (backend pytest + frontend strict build + Docker image build checks).
* **Render Blueprint (`render.yaml` + root `Dockerfile`)**: Single-container multi-stage Docker web service with `/api/v1/health` readiness check.

---

## Complete 44-Endpoint API Reference

| # | Method | Path | Purpose |
| --- | --- | --- | --- |
| 1 | `GET` | `/api/v1/health` | Health probe reporting `boot_load_ms`, TCP/PD calibration metrics, and SQLite WAL chain integrity |
| 2 | `GET` | `/api/v1/ready` | Kubernetes readinessProbe confirming forecaster, underwriter, WAL integrity, and leader state |
| 3 | `GET` | `/metrics` | Prometheus text exposition metrics (`galla_http_requests_total`, 4xx/5xx counts, avg latency, per-route counters) |
| 4 | `GET` | `/api/v1/merchants` | Lists seeded and custom uploaded storefronts with underwriting summary, Safe-to-Spend & Hinglish Soundbox brief |
| 5 | `POST` | `/api/v1/galla/upload-merchant-csv` | Ingests any custom merchant settlement CSV (`txn_date, settlement_inr`) with automatic `<28d` cold-start cap |
| 6 | `GET` | `/api/v1/fixtures/{filename}` | Serves the 3 Mod-36 valid GST invoice PDFs and 4 merchant settlement CSVs (including 18-day cold-start CSV) |
| 7 | `POST` | `/api/v1/galla/analyze-invoice-and-cliff` | Parses uploaded GST PDF (Mod-36 + SHA-256 dedup), supports multi-invoice stacking, forecasts 14-day TCP cliff, generates RBI Para 6 KFS offers & Slow-Day Flex-EDI table |
| 8 | `POST` | `/api/v1/galla/analyze-whatsapp-bill` | Deterministically parses raw Hinglish WhatsApp distributor bills (Mod-36 GSTIN + SHA-256 dedup) and runs full Cliff + KFS pipeline |
| 9 | `POST` | `/api/v1/galla/disburse` | Executes Direct-to-Supplier disbursal behind `X-Idempotency-Key` (replays exact retries; HTTP `409` on payload mutation), anchors WAL Merkle, and mints Ed25519-signed RBI KFS PDF |
| 10 | `GET` | `/api/v1/galla/kfs/{loan_id}.pdf` | Downloads real binary Ed25519-signed RBI Standardized Key Facts Statement (KFS) PDF with embedded verification QR |
| 11 | `POST` | `/api/v1/galla/cooling-off-exit/{loan_id}` | Computes and executes RBI 3-day penalty-free Cooling-Off exit (principal + exact pro-rata APR, `Rs.0` foreclosure penalty) |
| 12 | `POST` | `/api/v1/galla/mdr-arbitrage` | Computes NPCI Oct 15, 2026 `0.4%` P2M MDR vs. unlocked verifiable credit limit & early-pay supplier discount ROI (`4.35x`) |
| 13 | `POST` | `/api/v1/galla/stress-test` | Runs live 600-merchant portfolio macro shock (`-30%` demand, `+15%` inflation, P2M boost) optimizing PD cutoff under RBI 5% DLG |
| 14 | `POST` | `/api/v1/galla/run-benchmark` | Runs pre-warmed isolated 500-request single-thread underwriting benchmark (`p99 = 1.305ms`, `zero_state_pollution=true`) |
| 15 | `POST` | `/api/v1/galla/adversarial-drills` | Fires 5 live fault-injection drills (Mod-36 tamper, double-financing replay, 18-day cold-start cap, monsoon shield, `-30%` DLG survival) |
| 16 | `GET` | `/api/v1/galla/cadence/{merchant_id}` | Runs CADENCE counterparty recurrence & missing-payment early-warning detector (`P_absent` & upcoming 7-day obligations) |
| 17 | `GET` | `/api/v1/galla/autopilot/mandate` | Returns current Ed25519-signed Scoped Treasury Mandate bounds and recent autonomous execution log |
| 18 | `POST` | `/api/v1/galla/autopilot/mandate` | Live-updates and re-signs merchant Scoped Treasury Mandate bounds (active toggle, spend cap, min profit floor, max Flex-EDI %) |
| 19 | `POST` | `/api/v1/galla/autopilot/execute-cycle` | Executes 3-event zero-click backend cycle (disburses valid profitable GST PDF; aborts duplicate replay & tampered GSTIN) |
| 20 | `GET` | `/api/v1/galla/autopilot/stream` | Live FastAPI Server-Sent Events (SSE) stream pushing Soundbox ticks, CADENCE alerts, autonomous disbursals & autonomous aborts |
| 21 | `POST` | `/api/v1/galla/split-settlement` | Routes daily Soundbox collections via Paytm Multi-Bank Split Settlements (`@pthdfc/@ptaxis/@ptsbi/@ptyes`) with Monsoon Slow-Day `Rs.0` Shield |
| 22 | `POST` | `/api/v1/galla/npci-purpose-check` | Enforces NPCI Credit Line on UPI Purpose-Tagging (Sept 18, 2026 Sec 26.8) approving wholesale MCCs and blocking gaming/personal MCCs |
| 23 | `GET` | `/api/v1/galla/collect-before-credit/{merchant_id}` | Generates 0%-interest verified Paytm UPI payment link & Hinglish nudge to recover overdue B2B buyer inflows before borrowing |
| 24 | `GET` | `/api/v1/galla/uli-packet/{merchant_id}` | Emits standardized RBIH Unified Lending Interface (ULI) pseudonymized origination packet (138 live lenders, ~60% lower cost) |
| 25 | `GET` | `/api/v1/galla/dlg-disclosure` | Returns Ed25519-signed RBI Para 23 & Para 26 Frozen DLG Set monthly disclosure JSON (`<5%` cap, 120-day invocation SLA) |
| 26 | `GET` | `/api/v1/galla/audit/integrity` | Verifies unbroken SQLite WAL SHA-256 hash chain and returns recent audit events + current Merkle root |
| 27 | `GET` | `/api/v1/galla/audit/merkle-proof/{event_id}` | Returns `O(log N)` binary SHA-256 Merkle sibling inclusion proof for offline browser Web Crypto verification |
| 28 | `GET` | `/api/v1/galla/dpdp` | Returns DPDP Act India localization status, itemized consent receipts, and 2-tier storage retention status |
| 29 | `POST` | `/api/v1/galla/dpdp/consent` | Updates granular DPDP merchant consent toggles with fresh cryptographic receipt IDs |
| 30 | `POST` | `/api/v1/galla/dpdp/erase-optional` | Erases raw uploaded invoice PDFs while retaining pseudonymized statutory RBI KFS/DLG audit hashes |
| 31 | `POST` | `/api/v1/galla/reset` | Resets deduplicator, scoped mandate, DLG tracker, cache, circuit breakers, DLQ, credit accounts, and SQLite WAL ledger |
| 32 | `GET` | `/api/v1/sys/overview` | Unified distributed systems snapshot (TTL+LRU cache, circuit breakers, leader/CAP, shard route, pools, DLQ, active locks, sagas) |
| 33 | `POST` | `/api/v1/sys/saga/execute` | Executes 4-step orchestrated Disbursal Saga (supports Step-3 bank timeout fault injection triggering `C2 -> C1` rollback) |
| 34 | `POST` | `/api/v1/sys/concurrency/race-drill` | Fires 16 synchronized threads against one account proving Optimistic CAS allows exactly 1 winner and blocks 15 conflicts |
| 35 | `GET` | `/api/v1/sys/db/n-plus-one-benchmark` | Runs Primary-to-Replica write probe + live N+1 (`51` SQL queries) vs Indexed Batch JOIN (`1` SQL query) with `EXPLAIN QUERY PLAN` |
| 36 | `POST` | `/api/v1/sys/resilience/circuit-and-dlq-drill` | Trips Partner RE 3-state Circuit Breaker `CLOSED -> OPEN` and routes retry-exhausted callback into Dead Letter Queue (DLQ) |
| 37 | `POST` | `/api/v1/sys/dlq/republish/{message_id}` | Republishes dead-lettered message from DLQ and reprocesses cleanly after downstream recovery |
| 38 | `POST` | `/api/v1/sys/cron/trigger/{job_id}` | Triggers singleton Cron Job (`CRON_MORNING_SOUNDBOX_BRIEF`, `CRON_NIGHTLY_TCP_RECALIBRATION`, `CRON_MONTHLY_RBI_PARA23_DLG`) only on elected leader |
| 39 | `POST` | `/api/v1/integrations/whatsapp/send-template` | Dispatches (or dry-run validates) Meta WhatsApp Cloud API Graph v26.0 Utility Template behind `meta_wa_cb` + retry backoff |
| 40 | `GET` | `/api/v1/webhooks/meta` | Official Meta WhatsApp Cloud API `hub.mode=subscribe` & `hub.challenge` webhook handshake endpoint |
| 41 | `POST` | `/api/v1/webhooks/meta` | Inbound Meta webhook enforcing constant-time `X-Hub-Signature-256` HMAC-SHA256 verification (`401` on tamper) and async queue ingest |
| 42 | `POST` | `/api/v1/webhooks/qstash/dispatch` | Upstash QStash v2 signed callback verifier checking `Upstash-Signature`, `Upstash-Retried`, and `Upstash-Message-Id` |
| 43 | `POST` | `/api/v1/sys/webhooks/simulate-signed-roundtrip` | Generates real Meta & QStash HMAC-SHA256 headers and proves valid body verification vs. 1-byte tamper rejection |
| 44 | `WS` | `/ws/galla/telemetry` | Bidirectional WebSocket streaming live node ID, leader election state, cache hit rate, circuit breaker state, DLQ depth, and audit count |

---

## Submission Metadata & Governance Notice

| Field | Details |
| --- | --- |
| **Project** | Paytm Galla Autopilot (v5.0) - Autonomous AI Soundbox Treasury, Counterparty Cash-Cliff Shield & Split-Settlement Credit Engine |
| **Team** | Aliens (Shashank Tomar & Shashank Kumar) |
| **Event & Track** | Paytm Build for India AI Hackathon 2026 (Gurugram Edition) - Theme: Credit (Grow the Book and the Segments) & Payment Mix |
| **Verification Baseline** | 62/62 unit, adversarial & FastAPI E2E contract pytest cases passing; TypeScript + Vite production build verified; Docker/K8s/Nginx/Postgres manifests validated |

**Regulatory & Trademark Disclaimer:** This repository is an independent technical RFC prototype prepared for hackathon evaluation and is not an official product, endorsement, or production release of One97 Communications Limited (Paytm), NPCI, RBI, RBIH, Meta, or partner Regulated Entities (HDFC Bank, Aditya Birla Finance, Hero FinCorp). All statutory workflows align strictly with RBI Digital Lending Directions, 2025 (`RBI/2025-26/36`), NPCI UPI Consolidated Circular (Sept 18, 2026) & UPI MDR Framework (Oct 15, 2026), and DPDP Rules 2025 as prototype engineering demonstrations; live credit origination requires formal partner RE credit-committee and ULI sandbox approvals. All third-party names and trademarks belong to their respective owners.
