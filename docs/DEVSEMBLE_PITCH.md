# Paytm Galla Autopilot

**Evidence-first merchant treasury and working-capital decisioning**

## Project summary

Galla Autopilot is a proposed merchant-finance decisioning layer for Paytm for Business. It helps a merchant understand an upcoming cash shortfall, recover overdue business receivables where possible, compare transparent funding scenarios, and prepare a controlled supplier-payment decision for a regulated lender to review.

The product is designed for merchants with recurring supplier obligations and/or regular B2B receivables: pharmacies, electronics retailers, kirana wholesalers, auto-parts dealers, distributors and other small businesses. It is not limited to one merchant category.

## Problem

Small merchants can have healthy sales and still face a short-term liquidity gap. QR collections fluctuate by day, while supplier invoices, rent, payroll and wholesale payment deadlines are comparatively rigid. A delayed B2B buyer payment can force a merchant to miss an early-payment discount or seek expensive short-term funding. A flat daily repayment schedule can also put pressure on cash flow during a weak trading day.

Most tools show a balance or a credit offer in isolation. The merchant needs a single explanation of what is due, what is expected, which receivables may be late, what financing would actually cost, and what action is safe to take next.

## Solution

Galla turns merchant cash-flow evidence into an explainable sequence of decisions:

1. **Build the position:** ingest a merchant-authorized settlement export, sample transaction history and supplier invoices; show a 14-day forecast with uncertainty bands.
2. **Detect a cash cliff:** compare forecasted inflows with invoice due dates, known recurring outflows and a configurable minimum cash buffer.
3. **Collect before credit:** identify a potentially late recurring B2B receivable and prepare a reviewable reminder/payment-URI preview before computing the residual funding gap.
4. **Compare options:** normalize indicative lender offers using total credit cost, APR, fees, tenor, repayment method and merchant affordability. Do not present a model estimate as a lender sanction.
5. **Apply merchant controls:** validate supplier identity and invoice evidence, enforce a bounded mandate, and stop on duplicate, stale, tampered or low-benefit cases.
6. **Create auditable instructions:** in this prototype, generate a sandbox supplier-payment instruction and a signed disclosure-data preview. A regulated lender must perform KYC, underwriting, sanction, issue the statutory KFS and execute any permitted disbursal.
7. **Monitor and reconcile:** maintain event receipts, idempotency keys, retry history, exceptions and an audit trail so the merchant can understand pending, successful, failed, reversed or unknown outcomes.

## What is unique

- **Recovery-first funding:** the system estimates the residual funding gap after a potentially overdue receivable, rather than immediately steering a merchant toward borrowing.
- **Invoice-to-cash-cliff link:** supplier invoice due dates and early-payment terms are combined with expected merchant cash flows.
- **Merchant-defined guardrails:** a mandate can bound maximum exposure, repayment sweep, supplier allowlist and minimum modeled benefit. The prototype signs this mandate locally; real execution requires an approved RE/Paytm authorization service.
- **Slow-day protection:** a configurable Flex-EDI simulation reduces the modeled sweep on weak days rather than assuming a fixed amount can always be collected.
- **Evidence and explainability:** each decision exposes the source invoice, extraction fields, forecast interval, policy checks, assumed costs and sandbox status.
- **Designed for progressive adoption:** start in read-only shadow mode, then add assisted reminders and lender offers, and consider bounded automation only after risk, compliance and reconciliation gates pass.

## Paytm adaptation path

The intended Paytm fit is a contextual decision layer beside Paytm for Business merchant workflows, using only approved and merchant-consented payment and settlement information. Paytm publicly offers merchant acceptance surfaces including QR, Soundbox and payment links, alongside settlement and business financial-services products. Galla would not replace those surfaces: it would turn permitted evidence into a clearer cashflow and action workflow, while a contracted regulated entity (RE) remains responsible for credit decisions and statutory disclosures. Public Split Settlement documentation describes linked-account/vendor allocation and reconciliation; Galla does not assume that interface is a generic loan-repayment sweep API.

The first pilot should be read-only. Paytm and its partner RE would need to provide sandbox contracts and agree the source of truth for settlement events, beneficiary verification, payment links, lender offers, KFS, repayment and reversal callbacks. Galla does not currently connect to Paytm production APIs, Soundbox telemetry, Split Settlements, ULI or a lender.

## Engineering

The repository contains a React/TypeScript interface, FastAPI services, PostgreSQL persistence, Redis cache/lease/pub-sub adapters, Nginx reverse-proxy/load-balancing configuration, a transactional outbox worker, inbox deduplication, retry/backoff/DLQ handling, Meta webhook HMAC validation, QStash JWT verification, SSE/WebSocket telemetry, Docker Compose and Kubernetes deployment scaffolds. It also includes tests and isolated labs for saga compensation, optimistic/pessimistic locking, race conditions, query optimization, indexing, partitioning, replication and consistent hashing.

Not every distributed-systems feature is a production service. The architecture status table in the README identifies which paths are runnable and which are demonstrations or integration scaffolds.

## Success metrics for a partner pilot

A partner should set the thresholds after the shadow phase. Useful measures include forecast calibration and error by merchant segment; false-positive and missed cash-cliff rates; invoice correction and duplicate-detection rates; amount and share of cash gaps resolved by receivable collection; offer comprehension; merchant opt-in and complaint rates; total borrowing cost; payment/reversal/reconciliation exceptions; delinquency and fraud outcomes; API availability, latency, queue lag and recovery time.

No uplift, default reduction, loss rate, conversion rate or revenue impact is claimed from the synthetic prototype dataset.

## Current prototype boundary

This is a student-built integration prototype, not an official Paytm product. It uses synthetic merchant data and sandbox adapters. It does not sanction loans, verify a live payment link, send WhatsApp messages in the default configuration, move funds, create a regulated KFS, or operate as a regulated lender. Live Paytm, Meta and QStash credentials, partner APIs, legally reviewed consent, model validation, security testing and operational controls are prerequisites for any external pilot.
