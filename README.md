# Paytm Galla Autopilot v6.1.0

**Evidence-first merchant treasury and working-capital decisioning prototype**

Galla helps a merchant understand a near-term cash shortfall before deciding whether to borrow. It combines transaction-cadence signals, invoice evidence, cash-flow forecasting, lender-offer comparison, bounded decision rules, audit evidence and payment-workflow simulation.

> **Honest product boundary:** this repository is a student-built prototype and integration reference. It is not a Paytm product, does not connect to Paytm's production systems, does not sanction credit and does not move money. Every payment outcome is explicitly marked `SANDBOX_ONLY`. The KFS PDF is an illustrative, signed data preview, not a statutory document issued by a regulated entity (RE).

## What a merchant actually does

1. **Understand today's position.** Select a sample merchant or upload a merchant settlement CSV. The application calculates a 14-day cash-flow view and a conservative safe-to-spend estimate.
2. **Add a payable.** Upload a sample GST invoice PDF or paste a supplier message. Galla extracts invoice details, checks GSTIN structure/checksum and hashes the source document to detect exact duplicate uploads.
3. **Recover before borrowing.** Counterparty cadence highlights expected buyer inflows that may be late. Galla prepares a payment-URI preview and WhatsApp reminder draft. It does not verify a VPA, create a bank payment mandate or send the reminder without configured external credentials and consent.
4. **Compare a funding scenario.** The underwriting model estimates risk and presents illustrative offers. The merchant mandate applies amount, sweep and minimum-benefit limits.
5. **Run a sandbox decision.** The decision engine either explains why it stopped or creates a sandbox supplier-payment instruction and an Ed25519-signed KFS data preview. No live lender or bank is called.
6. **Inspect the evidence.** The audit ledger, Merkle proof, queue, resilience and database labs show how the decision was reached and how the service behaves under failure.

## Product differentiation

- **Collect-before-credit:** attempt recovery of a recurring receivable before calculating a funding need.
- **Invoice-backed cash cliff:** connect a supplier invoice and its early-payment terms to a 14-day cash-flow forecast.
- **Explainable decision gates:** duplicate document, merchant affordability, supplier identity, mandate scope, benefit floor and portfolio policy are separate, inspectable checks.
- **Slow-day protection concept:** model a variable settlement sweep that can reduce to zero when a merchant has a weak day. This is a proposed policy simulation, not a live Paytm Split Settlements feature.
- **Evidence-first audit:** retain hashes, event IDs, model assumptions and a verifiable signature over the sandbox disclosure payload.
- **Merchant-readable UX:** each output explains the next action and clearly distinguishes evidence, model estimate, assumption and external confirmation.

## Architecture

```text
Merchant UI (React + TypeScript)
        |
Nginx reverse proxy / API gateway / least-connection load balancing
        |
  FastAPI API nodes  <---->  Redis cache / lease / pub-sub
        |
PostgreSQL primary ---- physical streaming standby
        |
Transactional outbox -> worker -> optional QStash delivery
        |
Meta webhook receiver (HMAC) -> durable inbox -> outbox -> parser/review queue
```

The codebase also contains focused engineering labs for:

| Area | Runnable evidence in this repo | Boundary |
|---|---|---|
| Cache | Redis JSON cache with bounded process-local TTL fallback | Local fallback is not shared across replicas |
| API gateway | Nginx reverse proxy, rate limit, least-connection upstream, request IDs, timeouts | Single Nginx instance in Compose |
| Database | PostgreSQL primary and physical streaming standby; SQLAlchemy pool; indexes and monthly partitions | Read routing is not yet implemented for every query |
| Idempotency | Persistent database claims, payload hash conflict detection and replay response | Downstream partner idempotency must also be implemented |
| Messaging | Transactional outbox, inbox deduplication, worker retries, stale lease recovery and DLQ state | At-least-once delivery; consumers must be idempotent |
| QStash | JWT signature verification with body, URL, issuer and time claims | Requires real QStash credentials and a public callback URL |
| WhatsApp | Actual Cloud API webhook envelope parsing, HMAC verification, persistent consent receipts and authenticated template adapter | Live sending requires partner-attested opt-in, approved templates and Meta credentials |
| Resilience | Circuit-breaker, timeout, retry and exponential-backoff labs | Partner RE calls are mocked; no lender adapter is connected |
| Transactions | Saga compensation and optimistic/pessimistic locking labs | Sandbox account ledger, not a banking ledger |
| Coordination | Redis lease with fencing token for the distributed cron path; leader-election lab | Production-grade coordination still needs operational monitoring |
| Real-time | SSE and WebSocket telemetry endpoints | Demo stream; not a durable event replay service |
| Sharding | SHA-256 virtual-node consistent-hash router | Routing lab only; Compose runs one PostgreSQL primary/standby pair |
| CAP and consistency | Primary/replica and cache behaviour documented and demonstrated | No claim of globally linearizable reads |
| CI/CD | GitHub Actions test/build/docker build workflow | Deployment secrets, registry and production rollout are operator-owned |

### Key design choices

- **PostgreSQL is the source of truth** for idempotency, inbox receipts, outbox events and saved KFS previews in the distributed Compose topology.
- **The transactional outbox** prevents an API request from committing application state while silently losing its event. Delivery is at-least-once, so message consumers must deduplicate.
- **`FOR UPDATE SKIP LOCKED`** lets multiple PostgreSQL workers claim different outbox rows without claiming the same row concurrently.
- **Optimistic version checks** suit short edits; pessimistic row locks suit tightly scoped balance mutations. A production lender integration would additionally need a partner-provided idempotency key and reconciliation API.
- **The read replica is asynchronous.** A read-after-write may be stale. Decisions, mandates, idempotency and any financial state must read from the primary unless a consistency contract explicitly permits otherwise.
- **Consistent hashing is a routing strategy, not sharding by itself.** The demo ring shows assignment and remapping behaviour; provisioning and migration of separate shard databases are not included.
- **The CAP trade-off is explicit:** during a network partition, financial writes should favour consistency and fail closed; non-critical cached insights may be stale or unavailable.

**Important multi-replica boundary:** the PostgreSQL-backed idempotency, inbox, outbox and KFS artifact paths are shared. The Merkle audit ledger, merchant profiles, demo saga account store and several system labs still use local SQLite or process memory. The Kubernetes scaffold documents this limitation; those stores must move to shared durable services before a real multi-pod pilot.

## Quick start on Windows PowerShell

Prerequisites: Python 3.12, Node.js 22 and npm.

Terminal 1:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\start_backend.ps1
```

Terminal 2:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\start_frontend.ps1
```

Open `http://localhost:5173`. The API runs at `http://127.0.0.1:8000`; interactive API docs are at `http://127.0.0.1:8000/docs`.

The backend script installs Python dependencies, runs the complete test suite, then starts the API. The first boot may rebuild the bundled scikit-learn model if its schema or scikit-learn version does not match the installed runtime. The default WhatsApp route is a dry-run; live delivery requires partner-attested consent, a service token, approved templates and Meta credentials.

## Full local infrastructure with Docker Compose

1. Copy `.env.example` to `.env`.
2. Change `POSTGRES_PASSWORD` and `REPLICATION_PASSWORD` before sharing the machine or exposing ports.
3. Run:

```bash
docker compose up --build
```

4. Open `http://localhost:8080`.

Compose starts Nginx, the React static frontend, two API nodes, a background worker, PostgreSQL primary, a physical streaming standby and Redis. Only Nginx is exposed to the host. The database and Redis ports remain on the internal Compose network.

To stop the environment:

```bash
docker compose down
```

To destroy local state and data volumes (irreversible):

```bash
docker compose down -v
```

## Verify locally

```powershell
cd backend
python -m pip install -r requirements.txt
python -m pytest -q
```

The current backend release test suite contains **58 automated tests**. Tests cover invoice parsing, checksum and duplicate handling, synthetic forecasting, sandbox guardrails, KFS preview signing, cache/resilience primitives, concurrency labs, saga compensation, outbox recovery, persistent idempotency, webhook parsing and hash-ring remapping.

The frontend production build is `npm run build` in `frontend/`. Docker Compose additionally tests the frontend build as part of its image build. Do not interpret backend tests as proof that a full Kubernetes or external-provider deployment has passed.

For the exact checks performed while packaging this release—and the checks that could not be run in this environment—see [`docs/RELEASE_VERIFICATION.md`](docs/RELEASE_VERIFICATION.md).

## Merchant UI walkthrough (v6.1)

The frontend now has seven task-oriented workspaces: **Overview**, **Collections**, **Supplier bills**, **Settlement guard**, **Autopilot & mandate**, **Engineering**, and **Risk & governance**. Switch among the bundled pharmacy, electronics and kirana merchant profiles to see sector-specific buyers and invoice fixtures. Begin on Overview, prepare the overdue buyer reminder, load the selected merchant’s GST invoice in Supplier bills, inspect the forecast and economics, then run the three-case backend decision cycle. The explicit supplier-instruction action creates a sandbox instruction only.

For the exact 5-minute judge narrative and the Paytm product-fit boundaries, see [`docs/JUDGE_STORYLINE.md`](docs/JUDGE_STORYLINE.md). The Collections page prepares a reminder draft and displays an unverified UPI URI preview; it does not send a message or verify a payment. The Settlement guard page labels its repayment-reserve calculation as a separate hypothesis and does not claim the public Paytm Split Settlement product provides a generic loan-repayment sweep.

## API surface and operator checks

- `GET /api/v1/health`: runtime health, model metrics, persistence, cache and sandbox status.
- `GET /api/v1/merchants`: sample and uploaded merchants.
- `POST /api/v1/galla/analyze-invoice-and-cliff`: invoice parse and cash-cliff analysis.
- `POST /api/v1/galla/disburse`: idempotent sandbox payment instruction; never moves funds.
- `GET /api/v1/galla/kfs/{loan_id}.pdf`: signed illustrative KFS data preview.
- `POST /api/v1/webhooks/meta`: Meta HMAC-verified webhook receiver.
- `POST /api/v1/integrations/whatsapp/consent`: record/revoke partner-attested WhatsApp consent (requires `X-Integration-Token`).
- `POST /api/v1/integrations/whatsapp/preview-template`: safely constructs a Meta Utility Template payload without contacting Meta or sending a message.
- `POST /api/v1/integrations/whatsapp/send-template`: dry-run by default; live sends require service authentication and an active consent receipt.
- `POST /api/v1/webhooks/qstash/dispatch`: QStash JWT-verified callback receiver.
- `GET /api/v1/sys/overview`: engineering telemetry snapshot.
- `GET /docs`: interactive OpenAPI docs.

See `docs/DEMO_RUNBOOK.md` for a judge-facing walkthrough, `docs/DEVSEMBLE_PITCH.md` for copy-ready project framing, `docs/PAYTM_ADOPTION_BLUEPRINT.md` for a staged integration proposal, `docs/INTEGRATION_CONTRACTS.md` for the external contracts, and `infra/k8s/README.md` for Kubernetes prerequisites. `docs/TECHNICAL_REFERENCES.md` records the reference snapshot and version checks.

## Security and production-readiness boundaries

Before any real-world pilot, the project needs (at minimum): Paytm-approved API access and architecture review; a contracted regulated lender; security and privacy assessment; a production secrets/KMS setup; data-retention and consent policy approval; approved payment and webhook integrations; independent model validation; penetration testing; fraud/AML controls; monitoring and incident response; load and disaster-recovery tests; and a legally reviewed customer journey.

The `.env.example` values are local development placeholders only. Never put production secrets, live customer data, bank credentials or signing keys in the repository. Production mode refuses to start without required signing, webhook, integration and cron secrets; the operator must provide them through a secret manager and configure allowed origins. Internal cron triggers require `X-Cron-Token`.

## Project structure

```text
backend/app/       FastAPI API, forecasting, policy, governance and adapters
backend/tests/     Automated test suite
backend/fixtures/  Synthetic demo GST PDFs and CSV data
backend/models/    Versioned synthetic training bundle
frontend/          React + TypeScript merchant console
infra/nginx/       Gateway and load-balancer configuration
infra/postgres/    Primary/standby bootstrap and partitioned schema
infra/k8s/         Kubernetes API/worker/frontend/gateway/HPA/CronJob scaffolds
docs/              Adoption blueprint, demo runbook and integration contracts
```
