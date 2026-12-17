# Changelog

## v9.0.0 - Paytm Hackathon Final (Merchant-First UX + Judge Inspector + 6-Scenario Live Simulator)

- Rebuilt the primary Overview into a calm, jargon-free Merchant-First workspace highlighting three everyday metrics: Safe-to-Spend Today, Overdue Buyer Cash (0% First), and Net Supplier Discount vs. Credit Cost.
- Added `JudgeInspectorDrawer.tsx` (`Ctrl+Shift+J` or topbar button) moving deep ML calibration stats, 8-gate policy traces (`G1-G8`), 4-truth reconciliation tables, 8-stage latencies, offline Web Crypto Merkle verification, and one-click `.md` / `.json` Readiness Summary exports cleanly out of the merchant's primary screen.
- Added `backend/app/scenario_simulator.py` + `ScenarioSimulatorBar.tsx` with 6 live deterministic demo scenarios: Normal Cycle, Festival Surge +40%, Monsoon/Bandh Slump -35%, B2B Buyer 7-Day Delay, Fake Cousin GSTIN / Collusion Attempt, and Revolving DLG Toggle.
- Upgraded `SoundboxMunimCard.tsx` with dual-display Hinglish/English voice prompts, 2/day low-priority nudge cap visibility, and explicit 3-truth separation (Payment Truth, Soundbox Alert Truth, Bank UTR vs. Pending Batch).
- Added `ZeroDebtAndReminderCard.tsx` pairing a cadence-respecting, merchant-approved buyer reminder draft with a Zero-Debt Win receipt whenever unnecessary debt is avoided or non-compliant/collusive drawdowns are blocked.
- Merged best-of Cashflow-First capabilities: strict buyer receivables CSV importer (`receivable_ledger.py` + `sample_buyer_receivables.csv`), non-mutating Day-1..14 recovery what-if planner (`cashflow_product.py` + `CashflowPlanPage.tsx`), strict opening-cash withholding & `minimum_cash_buffer_inr` reserve (`cashflow_forecaster.py`), optimistic-versioned follow-up actions (`persistence.py`), source-labelled Partner Readiness Brief PDF (`partner_packet.py`), and `docs/EDGE_CASE_MATRIX.md` + `docs/V8_PRODUCT_SPEC.md`.
- Added `backend/tests/test_v9_hackathon_final.py` (14 tests) + merged `backend/tests/test_cashflow_v8.py` (11 tests) -> **107 total automated tests across 5 suites**.

## v8.0.0 - Paytm Adaptation & Unified Pipeline Release

- Integrated `G7_ANTI_COLLUSION_CADENCE_SHIELD` and `G8_RBI_PARA20_CLOSED_END_DLG` directly into the live 8-gate `ScopedTreasuryAutopilot` state machine (`backend/app/treasury_autopilot.py`).
- Added `backend/app/pipeline_orchestrator.py`: unified single-call 8-stage treasury pipeline (`POST /api/v1/galla/pipeline/run`), dual-display Paytm AI Soundbox payload builder (`GET /api/v1/v8/soundbox-preview/{merchant_id}`), and assumption-labelled bottom-up Paytm adaptation P&L simulator (`POST /api/v1/v8/paytm-impact-sim`).
- Upgraded UI from raw developer JSON dumps to cohesive fintech cards: `SoundboxMunimCard.tsx` (dual-display AI Soundbox preview + Cash-Balance Illusion bar), `PipelineRunnerCard.tsx` (1-click 8-stage pipeline with waterfall & clickable KFS PDF), visual `V7GuardrailsPanel.tsx`, topbar `Hinglish / English` toggle, and direct KFS PDF download on `Supplier bills`.
- Fixed 5 defects found during v7.0 audit: `/api/v1/health` version (`6.1.0 -> 8.0.0`), hardcoded `City Clinic` inside SSE stream for `M0001`/`M0002`, hardcoded `v26.0` inside `galla_api.py` & `SystemsArchitectureLab.tsx`, non-existent `runtime_store.backend_name` (`-> runtime_store.dialect`), and unified `8.0.0` / `v27.0` version parity across Compose/K8s/UI.
- Added `backend/tests/test_v8_pipeline_and_fixes.py` (14 new tests -> 82 total automated tests).

## v7.0.0 - apex product, regulatory precision & production observability release

- Added `backend/app/paytm_core_guards.py`: RBI DLD 2025 Chapter VI closed-end vs. revolving DLG validator (blocks DLG on revolving credit), Four-Truth-Domain reconciler (Payment / Soundbox Device / Settlement UTR / Credit Truth), 3-signal anti-collusion shell-GSTIN guard, real documented Paytm `SplitSettlementInfo`/`splitRefundInfo` contract builder, versioned NPCI UPI MDR policy engine (`CURRENT_ZERO_MDR` default post-Oct 13 deferral vs. `PROPOSED_SEP2026_0_4_PCT` upside), and Human-Mind Munim behavioral layer (cash-balance illusion breaker, zero-debt-first sequencing, daily alert-fatigue cap).
- Added `backend/app/observability.py`: Prometheus `/metrics`, Kubernetes `/api/v1/ready`, per-IP token-bucket rate limiter (`HTTP 429`), `X-Request-ID`, `X-Process-Time-Ms`, and security headers.
- Upgraded Meta WhatsApp Cloud API default version from `v26.0` to `v27.0` (verified Dec 2026) while keeping Upstash QStash HS256 JWT verification.
- Added unified single-origin `StaticFiles` SPA fallback, root multi-stage `Dockerfile`, and `render.yaml`.
- Added `frontend/src/components/ErrorBoundary.tsx` and interactive `frontend/src/components/V7GuardrailsPanel.tsx` inside Risk & governance.
- Added `backend/tests/test_v7_apex_guards.py` (10 new unit tests -> 68 total automated tests) and scrubbed em dashes across Markdown docs.

## v6.1.0 - merchant experience and Paytm product-fit release

- Rebuilt the merchant console around a recovery-first command centre and seven task-oriented workspaces, including risk and governance.
- Connected the decision-cycle action to the live FastAPI `execute-cycle` endpoint, made its invoice fixture merchant-specific across pharmacy/electronics/kirana profiles, and surfaced the pass / duplicate-block / policy-block outcomes.
- Added invoice evidence, forecast and funding-economics flow with explicit sandbox instruction creation.
- Added a buyer collections workspace with copyable reminder and URI previews; it does not send messages or claim collection.
- Reframed settlement simulation so it does not imply Paytm Split Settlement is a generic repayment-sweep API.
- Added judge-facing storyline and clarified current public Paytm product-fit boundaries.
- Added a safe Meta Utility Template payload-preview endpoint so judges can inspect the integration request without sending WhatsApp.
- Added sector-specific buyer/supplier recurrence fixtures and a regression test for the three sample merchant profiles.
- Fixed relative WebSocket URL construction in the engineering workbench and updated the forecast component language.

## v6.0.0 - engineered prototype release

- Reframed Galla as evidence-first merchant treasury and working-capital decisioning, with an explicit student prototype / sandbox boundary.
- Added SQL-backed idempotency, inbox deduplication, transactional outbox, retry scheduling, stale-lease recovery and DLQ state.
- Added Redis-backed cache, pub/sub and fencing-token lease adapter with local development fallback.
- Added a separate outbox worker and optional QStash publishing adapter.
- Implemented Meta webhook envelope parsing and HMAC validation; guarded live WhatsApp sending behind integration authentication and partner-attested opt-in receipts.
- Protected production cron triggers with a dedicated shared secret.
- Added PostgreSQL primary/physical standby Compose topology, Nginx gateway, React static container, worker, Kubernetes API/worker/frontend/gateway/HPA/CronJob scaffolds.
- Corrected the consistent-hash router to use a SHA-256 virtual-node ring.
- Corrected the model and product language to distinguish synthetic estimates, policy simulations, draft payment previews and sandbox instructions from verified Paytm data or live financial actions.
- Added judge demo runbook, Paytm adoption plan, integration contracts, technical references and security guidance.
- Expanded backend tests to include durable consent state and integration guardrails.
