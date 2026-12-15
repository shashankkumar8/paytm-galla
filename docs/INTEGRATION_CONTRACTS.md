# External integration contracts and required partner inputs

All providers are optional in local development. Each integration must be enabled only after the corresponding partner approves the use case, credentials, scopes, data processing, security and operational process.

## Paytm merchant and settlement data

**Purpose:** provide merchant-authorized settlement history and status events for cash-flow features.

Required contract fields (illustrative, agree against the actual API schema):

- `event_id` (globally unique and stable), `event_type`, `occurred_at`, `received_at`.
- Merchant reference (pseudonymous where possible), settlement reference, source channel and transaction state.
- Gross amount, fees/taxes where applicable, net amount, currency and reversal/reference linkage.
- Event signature or authenticated transport, schema version and replay cursor.

Required behaviour: verify authenticity, persist inbox receipt, deduplicate by provider event ID, commit application state and outbox event atomically, reconcile missed events from a cursor, and treat late/out-of-order events as normal.

## Payment link / UPI collection provider

Galla currently creates a `upi://pay` URI preview only. A production provider must support:

- Server-side payment-link creation with merchant identity and amount validation.
- Provider-signed callback and a query API to resolve success, pending, expired, reversed and unknown statuses.
- Stable payment ID and idempotency key; expiry and amount/currency enforcement.
- Refund/reversal linkage and reconciliation export.

Never mark a receivable recovered based on a generated URI, a WhatsApp delivery receipt or a client-side redirect.

## Meta WhatsApp Cloud API

Required configuration:

- `META_APP_SECRET`, `META_VERIFY_TOKEN`.
- `META_WA_ACCESS_TOKEN`, `META_WA_PHONE_NUMBER_ID`.
- `META_GRAPH_API_VERSION` pinned to a partner-approved version.
- Approved Utility template names, language variants, template parameter order, opt-in evidence and opt-out handling.

The receiver verifies `X-Hub-Signature-256` against the raw request body, parses the actual Cloud API envelope, ignores status-only events for invoice parsing and stores provider message IDs for deduplication. Live sends are disabled unless credentials are present. Meta controls template approval, messaging windows and delivery semantics.

Official docs: https://developers.facebook.com/docs/whatsapp/cloud-api/

## Upstash QStash

Required configuration:

- `QSTASH_TOKEN` for publish calls.
- `QSTASH_DESTINATION_URL` as an HTTPS callback URL.
- `QSTASH_CURRENT_SIGNING_KEY` and `QSTASH_NEXT_SIGNING_KEY` for signature rotation.
- `QSTASH_CALLBACK_URL` exactly matching the URL bound into the QStash callback JWT.

The callback verifies the `Upstash-Signature` JWT, issuer, subject URL, expiry, not-before and body digest. QStash itself creates the production signature. The helper that creates a local token is strictly a test fixture and must never be used as a production publish header.

Official docs: https://upstash.com/docs/qstash/howto/signature

## Regulated entity / lender

Required integration capabilities:

- Consent-aware data intake and lender-controlled KYC/AML.
- Offer API with lender name, amount, tenor, APR, processing fee, all-in cost, repayment schedule, penal charges, cooling-off terms and KFS reference.
- Credit decision, sanction ID, lender-owned statutory KFS and grievance details.
- Direct-to-beneficiary disbursement instruction, beneficiary validation and signed status callbacks.
- Idempotency and transaction-status query API; reversal, refund and reconciliation support.
- Repayment ledger, closure statement and cooling-off / foreclosure calculations.

Galla's output is a decision package only. The regulated entity owns credit sanction and all regulated acts; the exact legal allocation must be confirmed by counsel and partner compliance teams.

## Split settlement provider

The current split-sweep module is a calculator. A real adapter would require the current Paytm product/API documentation, eligibility rules, settlement account ownership, consent evidence, schedule and rate limits, callback signature, reversal/chargeback semantics, cut-off times and reconciliation contract. The demo's 45% P10 threshold and sweep range are sample policy parameters, not Paytm's published product terms.

## Production secrets and key custody

Never store provider tokens, webhook secrets or signing keys in source control. In production use a managed secret store and KMS/HSM, rotate keys, record key IDs and enforce access separation. The local persistent Ed25519 key exists only for a repeatable development demo.
