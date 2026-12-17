# Galla v8 - product and engineering specification

## Product thesis

Collect before credit. Galla forecasts near-term merchant cashflow, separates cash from receivables and hypothetical recovery, and prepares evidence for an authorised lender only when a residual gap remains.

## Users

- Merchant owner / finance operator: reviews cash position, invoices and buyer receipts.
- Merchant support/operator: helps clean records and tracks follow-up tasks.
- Future regulated lender reviewer: independently validates a minimised readiness packet.

## Core use cases

1. Upload daily settlement history and provide the current available opening cash separately.
2. Forecast 14-day inflows at P10/P50/P90 and compare with a merchant-selected reserve.
3. Add supplier invoice evidence and due dates.
4. Upload a separate buyer receivables ledger; calculate unpaid amounts, age and disputed/paid status.
5. Simulate a potential recovery by amount/day without changing baseline cash or invoice status.
6. Create persistent follow-up, invoice-verification or lender-review preparation actions.
7. Export a source-labelled PDF readiness brief.

## ML contract

- Model family: three `HistGradientBoostingRegressor` models with quantile loss for P10/P50/P90.
- Training target: settlement amount scaled by lagged 28-day mean.
- Features: lag-1/lag-7, rolling 7/28-day mean and volatility, day-of-week encodings, weekend/salary/festival indicators, payment mix, average ticket, refund rate and merchant segment.
- Training panel: 600 synthetic merchants × 180 days. Train/calibration/test windows are chronological.
- Calibration: separate temporal calibration window widens lower/upper quantile interval.
- Inference: uploaded merchant daily settlement history, with cold-start/data-quality warnings.
- Output: 14-day P10/P50/P90 forecast, uncertainty range, modeled cliff and safe-to-spend calculation gated by opening cash.
- Limit: this is not an underwriting/PD model; no probability of default or loan approval is produced. Synthetic validation is not production evidence.

## Accounting and source invariants

- Settlement inflow history is not the same as current bank cash.
- Merchant-entered opening balance must be explicit; absent balance means no safe-to-spend/cash-gap conclusion.
- Buyer invoices are a separate ledger. They do not become cash until a verified receipt is reconciled.
- The recovery what-if is assumption-only and does not mutate baseline or ledger status.
- Task completion is a user/operator assertion that follow-up work was done, not proof of payment.
- A generated payment URI is not a payment confirmation. No URI is generated without a trusted configured payee.
- A readiness PDF is not a lender offer, KFS, sanction or disbursal instruction.

## State and persistence

Cashflow actions are persisted with action ID, merchant ID, type, title, description, status, version, idempotency key and event history. Transitions use expected version to reject stale writes. Receivable ledger re-uploads atomically replace the imported snapshot for that merchant. Uploaded records retain an unverified source classification.

## APIs

- `GET /api/v1/galla/cashflow-plan/{merchant_id}` - plan, forecast and scenario.
- `POST /api/v1/galla/upload-merchant-csv` - settlement history plus optional opening cash.
- `POST /api/v1/galla/receivables/{merchant_id}/upload` - separate receivables CSV.
- `GET /api/v1/galla/receivables/{merchant_id}` - imported receivable rows and summary.
- `GET /api/v1/galla/partner-readiness/{merchant_id}.pdf` - readiness brief.
- `GET /api/v1/galla/actions/{merchant_id}` - persistent actions.
- `POST /api/v1/galla/actions/{merchant_id}` - create idempotent action.
- `GET /api/v1/galla/actions/{merchant_id}/{action_id}/events` - action history.
- `POST /api/v1/galla/actions/{merchant_id}/{action_id}/transition` - versioned state change.

## Security and privacy requirements

Use least-privilege merchant access, server-side input validation, upload size/row limits, no secrets in source, protected production keys, consent-purpose records for future integrations, revocation handling, data minimisation, audit history and retention/deletion controls. Synthetic demo identities must never be mixed with real merchant records.

## Acceptance criteria

- A custom merchant with no opening balance is not assigned a cash gap.
- Settlement CSV rejects invalid/non-finite/negative amounts and missing dates.
- Receivables CSV rejects invalid/duplicate identities and invalid paid amounts.
- Paid and disputed invoices are excluded from recoverable balance.
- Recovery scenario cannot exceed the open receivable total and cannot mutate baseline.
- Action creation is idempotent; stale transitions fail.
- PDF identifies source types and limitations.
- Backend tests and route smoke tests pass; frontend production build is separately verified in a networked environment.
