# Paytm Galla Autopilot v5.0 -- Systems & Regulatory Architecture

## End-to-End Architecture Diagram

```text
+-----------------------------------------------------------------------------+
|  Paytm for Business Merchant App / React UI (5-Tab Galla OS + Web Crypto)   |
|  - ErrorBoundary + Mobile Strip   - Offline O(log N) Merkle Proof Verifier  |
+--------------------------------------+--------------------------------------+
                                       | HTTPS / REST / SSE / WebSocket
                                       v
+-----------------------------------------------------------------------------+
|  Nginx API Gateway (least_conn LB, Token-Bucket 100 req/s, X-Request-ID)    |
|  - /api/v1/galla/autopilot/stream (SSE unbuffered)  - /ws/ (Telemetry WS)   |
+--------------------------------------+--------------------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
|  FastAPI Multi-Node Pool (galla-api-1..N, HPA 3..20 pods, /metrics, /ready) |
|  - Observability Middleware: X-Request-ID, X-Process-Time-Ms, Security Hdrs |
|  - Resilience: TTL-LRU Cache, 3-State Circuit Breakers, Retry Backoff + DLQ |
+-------+------------------------------+------------------------------+-------+
        |                              |                              |
        v                              v                              v
+-------------------+    +---------------------------+    +-------------------+
| Redis Cluster     |    | ML & Treasury Core        |    | Webhooks & Comms  |
| - Fencing Locks   |    | - CADENCE Counterparty    |    | - Meta Graph v26  |
| - Leader Election |    | - Temporal Conformal 14d  |    |   X-Hub-Sig-256   |
|   (Split-Brain    |    | - Single-Thread Platt     |    | - Upstash QStash  |
|    Cron Guard)    |    |   GBDT Underwriter        |    |   HMAC + Pow(2)   |
+-------------------+    |   (p99 = 1.3 ms)          |    | - Soundbox Brief  |
                         | - Scoped Ed25519 Autopilot|    +-------------------+
                         |   (6 Deterministic Gates) |
                         +-------------+-------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
|  RBI Digital Lending Directions (DLD) 2025 & Audit Persistence Layer        |
|  - Para 6 Unbiased Multi-Lender KFS sorted by All-In APR                    |
|  - Para 17 Cooling-Off 0-Penalty Exit | Para 23 Frozen DLG Set (<= 5% cap)  |
|  - 4-Step Compensating Disbursal Saga + Optimistic CAS (0 Double-Spend)     |
|  - SQLite WAL / Postgres Primary (CP Ledger) + Read Replica (AP Analytics)  |
|  - Monthly Range Partitioning (merchant_settlements_p_YYYY_MM) + B-Tree Idx |
|  - Ed25519 Signed KFS PDF + SHA-256 Invoice Dedup + DPDP Consent Vault      |
+-----------------------------------------------------------------------------+
```

## Key Architectural Guarantees

1. **Deterministic ML & Zero-LLM Inference (`p99 = 1.3ms`)**:
   - CADENCE counterparty stream monitor detects overdue B2B buyer inflows and upcoming recurring supplier obligations.
   - Temporal Conformal Prediction (TCP) produces calibrated 14-day cashflow fan bounds (`p10`, `p50`, `p90`) and cash-cliff gap sizing.
   - Single-thread Platt-calibrated GBDT underwriter scores PD, exact additive attributions, and NPCI 2026 UPI MDR-to-Credit arbitrage.
2. **Scoped Ed25519 Treasury Autopilot (6 Gates)**:
   - Gate 1: Signed mandate active & ceiling check (`max_single_disbursal_inr`).
   - Gate 2: Official Indian Mod-36 GSTIN checksum + allowlist validation.
   - Gate 3: SHA-256 invoice replay deduplication.
   - Gate 4: RBI Para 23 Frozen DLG 5% cap headroom guard.
   - Gate 5: Net arbitrage floor (`early_discount_savings - total_credit_cost >= min_net_arbitrage_profit_inr`).
   - Gate 6: Direct-to-supplier disbursal + Ed25519-signed RBI KFS PDF + Merkle audit append.
3. **Distributed Systems & Storage**:
   - Optimistic CAS (`version` column) prevents concurrent double-spend across 16+ threads.
   - Fencing-token distributed locks + 4-step compensating saga guarantee zero balance leak on bank timeout.
   - Leader election prevents split-brain cron execution across API replicas.
   - PostgreSQL Primary (CP) / Read-Replica (AP) split with 4-shard consistent hashing and monthly range partitioning (`infra/postgres/01_schema_partitioning_indexes.sql`).
