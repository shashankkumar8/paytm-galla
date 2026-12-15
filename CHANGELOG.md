# Changelog

## v6.1.0 — merchant experience and Paytm product-fit release

- Rebuilt the merchant console around a recovery-first command centre and seven task-oriented workspaces, including risk and governance.
- Connected the decision-cycle action to the live FastAPI `execute-cycle` endpoint, made its invoice fixture merchant-specific across pharmacy/electronics/kirana profiles, and surfaced the pass / duplicate-block / policy-block outcomes.
- Added invoice evidence, forecast and funding-economics flow with explicit sandbox instruction creation.
- Added a buyer collections workspace with copyable reminder and URI previews; it does not send messages or claim collection.
- Reframed settlement simulation so it does not imply Paytm Split Settlement is a generic repayment-sweep API.
- Added judge-facing storyline and clarified current public Paytm product-fit boundaries.
- Added a safe Meta Utility Template payload-preview endpoint so judges can inspect the integration request without sending WhatsApp.
- Added sector-specific buyer/supplier recurrence fixtures and a regression test for the three sample merchant profiles.
- Fixed relative WebSocket URL construction in the engineering workbench and updated the forecast component language.

## v6.0.0 — engineered prototype release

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
