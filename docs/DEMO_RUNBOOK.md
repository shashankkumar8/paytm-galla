# Judge demo runbook (5-7 minutes)

## One-line explanation

**Galla is an evidence-first merchant treasury decision layer. It helps a merchant recover cash already owed, see an upcoming supplier cash cliff, compare the economics of early payment, and prepare a bounded next action before borrowing is considered.**

## Before the demo

### Local startup (Windows PowerShell)

1. In terminal 1, run `Set-ExecutionPolicy -Scope Process Bypass` and then `.\start_backend.ps1` from the repository root.
2. In terminal 2, run `Set-ExecutionPolicy -Scope Process Bypass` and then `.\start_frontend.ps1` from the repository root.
3. Open `http://localhost:5173`. The Vite dev server proxies `/api` and `/ws` to `http://127.0.0.1:8000`.
4. Confirm the top bar shows **API CONNECTED** and `GET /api/v1/health` returns `status: OK` with `execution_environment: SANDBOX_ONLY`.

Alternatively, use `docker compose up --build` and open `http://localhost:8080`. This path is included for environments with Docker; container image build and compose runtime still need to be verified on the target machine.

Use the preloaded merchant `M0000` and the bundled fixture `backend/fixtures/01_metro_pharma_gst_invoice.pdf`. All fixture data is synthetic. Do not upload real merchant, bank, GST or customer information during a public demo.

## The 6-minute walkthrough

### 1. Start with the merchant problem (45 seconds)

On **Overview**, show the overdue buyer receivable and the next supplier obligation. Say: "A merchant can be profitable on paper and still run out of cash on the day a wholesaler's invoice is due. Galla starts by finding cash already owed to the merchant, not by selling a loan."

Call out the API status and explain that this sample is synthetic. P10/P50/P90 represent forecast uncertainty, not guaranteed bank balances.

### 2. Recover before borrowing (45 seconds)

Open **Collections**. Show the overdue recurring buyer signal and the modeled cash-gap reduction if the buyer pays. Click **Prepare buyer reminder**, review and copy the draft.

Say: "This is a draft only. The demo has not verified the recipient's VPA, sent WhatsApp, received a payment or confirmed collection. A real pilot would use an approved Paytm payment-link contract, consented communication and verified callbacks."

### 3. Turn invoice evidence into a cash decision (75 seconds)

Open **Supplier bills** and click **Load sample invoice** or upload `01_metro_pharma_gst_invoice.pdf`. Show the extracted supplier, GSTIN validation, invoice number, due date, duplicate fingerprint and early-payment discount. Then show the 14-day cashflow trajectory and the illustrative lender cost comparison.

Explain: "The invoice is evidence. It changes the forecast and lets us compare the supplier discount against modeled financing cost. The lender scenarios are synthetic; they are not real lender offers or credit approval."

### 4. Run the three-case decision cycle (60 seconds)

Return to **Overview** and click **Run Galla decision cycle**. Walk through the live API response:

1. A policy-passing evidence case creates a sandbox supplier-instruction preview.
2. A duplicate invoice replay is blocked.
3. An invalid or unallowlisted supplier case is blocked.

Point out `financial_execution_performed=false` and `real_funds_moved=false`. This is a successful decision simulation, not a payment or lender sanction.

### 5. Show risk controls and operational engineering (90 seconds)

Open **Autopilot & mandate** to show merchant-scoped limits, minimum-benefit floor and the backend event stream. Open **Engineering** and choose a few reproducible demonstrations: idempotency and race handling, retry/circuit-breaker/DLQ behaviour, saga compensation, query optimization and signed webhook verification.

Open **Risk & governance** to show CSV intake, Hinglish bill parsing, purpose-specific consent controls, a model stress test and offline Merkle proof verification. These are prototype demonstrations, not legal certification or production audit assurance.

### 6. Explain the Paytm fit (45 seconds)

Open **Settlement guard**. Explain that its reserve/sweep control is a separate hypothetical simulation. Public Paytm Split Settlement documentation describes eligible order-level payment allocation to onboarded linked accounts/vendors and reconciliation; do not describe it as a generic loan-repayment sweep API.

Close with: "We are not asking Paytm to replace its payment acceptance, settlement or risk systems. We propose a merchant-authorized, read-only shadow pilot first, followed by an assisted workflow through approved Paytm contracts and a contracted regulated entity. Automation comes only after reconciliation, compliance, security and risk gates are proven."

## Judge questions to prepare for

**Does the demo move money?** No. It creates a sandbox supplier-instruction preview only.

**Is the KFS legally issued?** No. The disclosure is a prototype preview. The relevant regulated entity must issue the statutory KFS with its actual terms and authorized process.

**Is ULI integrated?** No. Galla creates a consent-scoped document package contract; no live RBIH ULI connection is configured.

**Is WhatsApp really sent?** No. The default demo is dry-run. Live sending requires service authentication, recorded opt-in and valid Meta configuration.

**What happens when a bank or partner times out?** The prototype exposes retry, idempotency, DLQ and saga-compensation demonstrations. A real integration must query partner transaction status before any retry that could duplicate a transfer.

**How does it integrate with Paytm?** Through approved merchant-authorized data and partner contracts. The repository contains prototype adapters and integration boundaries, not Paytm credentials or private API assumptions.

**Is this a guaranteed win?** No competition outcome can be guaranteed. The strongest presentation is a reproducible merchant problem, a live backend decision cycle, visible safety controls and a credible low-risk pilot proposal.
