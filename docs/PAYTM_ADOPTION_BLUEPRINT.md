# Paytm Galla Autopilot: staged Paytm adaptation proposal

## 1. Product thesis

Galla is a merchant cash-flow decisioning layer that can sit beside Paytm for Business workflows. It aims to identify a likely short-term cash gap, help the merchant recover due receivables first, compare appropriately disclosed funding options, and prepare a bounded decision for a regulated lender to approve.

The product should be pitched as an **integration proposal**, not as a system that already plugs into Paytm's settlement, Soundbox, UPI, lender or ULI infrastructure. The current repository uses synthetic merchants, sample settlement histories, local fixtures and sandbox adapters.

## 2. Merchant journey for an initial pilot

| Stage | Merchant experience | Paytm / partner capability required | Galla responsibility |
|---|---|---|---|
| Discover | Sees a cash-flow insight in Paytm for Business | Approved merchant-surface placement and consent UX | Produce a simple, explainable insight |
| Understand | Reviews expected inflows, invoices and cash shortfall | Merchant-authorized settlement and account data | Forecast the next 14 days and show uncertainty |
| Recover | Sends a reminder to an overdue buyer | Approved payment-link creation and WhatsApp Business messaging | Draft a reminder; verify delivery and collection status from provider callbacks |
| Compare | Views relevant lender offers | One or more contracted REs, offer APIs and current policy | Normalize total cost, APR, tenor, fees and repayment obligations |
| Authorize | Reviews a bounded supplier-payment instruction | RE KYC, underwriting, sanction, KFS, consent and payment execution | Enforce the merchant mandate and preserve evidence |
| Monitor | Sees collections and repayment status | Settlement and RE repayment callbacks | Reconcile events and explain exceptions |

## 3. Staged delivery plan

### Phase 0: joint discovery and compliance design

- Confirm the target merchant segment, user problem, eligibility and exclusions.
- Map each data field to its source, purpose, legal basis, consent, retention and deletion path.
- Agree whether Paytm acts only as a technology/distribution partner or has another regulated role. The contracted RE owns the credit decision and statutory disclosures.
- Review the customer journey, grievance routing, fraud controls, data protection, accessibility and operational ownership.
- Obtain sandbox documentation and named technical owners for each partner API.

**Exit gate:** signed architecture/data-flow review, API access plan, approved pilot segment and compliance sign-off.

### Phase 1: read-only shadow pilot

- Start with a small, consented cohort and a narrow merchant vertical.
- Ingest settlement events and invoices in read-only mode.
- Compare forecasted cash cliffs with later-observed outcomes.
- Report forecast coverage, false alerts, missed cash gaps, invoice extraction corrections and merchant usefulness.
- No automated lending offer, payment instruction or collection sweep is exposed to a merchant.

**Exit gate:** agreed model performance thresholds, data-quality targets, operational dashboards and an independently reviewed model card.

### Phase 2: assisted merchant workflow

- Enable merchant-reviewed buyer reminders and verified payment links through approved provider APIs.
- Show lender offers only after the RE has provided current and complete terms.
- Require explicit user confirmation for every step that creates a payment or credit obligation.
- Provide a clear status state for pending, successful, failed, reversed and unknown outcomes.

**Exit gate:** end-to-end reconciliation, customer support readiness, security testing and lender acceptance.

### Phase 3: bounded automation pilot

- Begin with a low exposure cap, a small opt-in cohort and explicit merchant-defined mandate limits.
- Apply maker-checker or step-up confirmation for new beneficiaries, changed bank details and high-risk cases.
- Fail closed on uncertain identity, duplicate invoice, stale data, provider outage, mandate mismatch or reconciliation gap.
- Monitor outcomes against a matched control cohort before expanding.

**Exit gate:** documented business benefit, credit quality, complaint rates, fairness checks, operational resilience and regulator/partner approvals as applicable.

## 4. Pilot success measures

Measure outcomes rather than promise unvalidated percentages:

- Cash-cliff forecast precision, recall and calibration by merchant segment.
- Percentage of cash gaps resolved through recovered receivables without new credit.
- Invoice extraction correction rate and duplicate-financing catch rate.
- Offer comprehension, comparison completion and merchant opt-in/opt-out.
- Total borrowing cost and repayment stress versus a comparable cohort.
- Payment success, reversal, timeout, duplicate and reconciliation-exception rates.
- **Day-45 Pilot Gate (Observable In-Pilot):** `>= 18%` recovery/discount conversion AND `7+ DPD Early Payment Default (EPD) < 2.0%` (auto-rollback if `EPD > 2.5%`).
- **Day-120 Vintage Scale Gate:** `90+ DPD Expected Loss < 3.5%` (auto-rollback if `> 4.2%`, 80 bps buffer below RBI's 5.0% closed-end DLG cap), alongside fraud loss, complaints and grievance resolution.
- API latency, availability, queue lag, DLQ volume, recovery time and data freshness.

Thresholds should be set jointly after the shadow phase and reviewed by Paytm and the RE. This repository does not establish those thresholds.

## 5. Paytm integration mapping

| Current prototype module | Proposed Paytm / partner interface | What is still needed |
|---|---|---|
| Settlement history loader | Merchant-authorized settlement events or export API | Event schema, authentication, consent and replay strategy |
| Invoice and cash-cliff engine | Invoice upload plus merchant-authorized transaction context | Production OCR/parser validation and source lineage |
| Counterparty cadence | Reconciled merchant transaction events | Stable counterparty identity and false-match controls |
| Reminder draft | Paytm payment-link service and Meta WhatsApp Cloud API | Link verification API, approved templates, opt-in and callback handling |
| Offer comparison | RE offer and KFS APIs | Contracted REs and current, complete offer schema |
| Supplier instruction | RE disbursal and beneficiary-verification APIs | Direct-to-beneficiary payment mandate and reconciliation callbacks |
| Settlement allocation lab | Paytm Split Settlement APIs for eligible order-level allocation to onboarded linked accounts / vendors and reconciliation | Product eligibility, linked-account onboarding, API contract, merchant consent and settlement constraints. The prototype reserve/sweep calculation is a separate hypothesis, not a documented Split Settlement loan-repayment feature |
| Audit preview | Paytm/RE audit, retention and signing services | KMS/HSM, immutable storage and legal retention rules |

## 6. Product-fit correction: Paytm settlement surfaces

Paytm's public Split Settlement documentation describes onboarding linked accounts/vendors, allocating order proceeds and applicable fees/commissions across those accounts, handling refunds, and vendor reconciliation. It should be integrated only for an approved allocation/reconciliation use case. Galla must not represent the product as a generic credit-repayment sweep API.

Paytm separately describes batch, same-day, on-demand and real-time settlement options, with settlement status/reporting and reconciliation tools. A pilot should first establish which settlement events and reporting exports Paytm will authorize for the merchant and the proposed use case.

The local slow-day reserve/sweep calculation is a hypothetical policy simulator. It is not a Paytm product capability and must not be represented as live settlement control. Any future repayment collection logic requires an explicit agreement with the relevant regulated lender and Paytm product owners, with settlement, consent, mandate, dispute and reconciliation controls.

Official product references (reviewed 16 December 2026):
- Paytm Split Settlement: https://www.paytmpayments.com/docs/split-settlement
- Paytm Settlement options: https://business.paytm.com/settlement
- Paytm Business products and APIs: https://business.paytm.com/
- Paytm Soundbox and partner-lender disclosure: https://business.paytm.com/soundbox

## 7. Regulatory implementation posture

The product design must be reviewed against the RBI Digital Lending Directions, 2025 and any subsequent amendments/circulars before implementation. The regulated entity must own the credit decision and statutory KFS. Where permitted, disbursal must follow the applicable direct-to-beneficiary requirements. Cooling-off is not universally three days: the RE's Board-approved policy must define the period, subject to applicable regulatory minimums and disclosures. The sample 3-day duration in this prototype is configurable demonstration data only.

The RBI Digital Lending Directions, 2025 describe RE responsibilities, end-beneficiary disbursal requirements and cooling-off requirements: https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12848&Mode=0

UPI MDR must be encoded as versioned policy data and checked against the current NPCI circular, merchant category and applicable exemptions. Do not use an MDR comparison to imply that avoiding official QR acceptance is a sound merchant strategy. The system should present cost transparency and compliant payment acceptance, not encourage MDR evasion.

## 8. What is deliberately not claimed

- No production Paytm API or Soundbox stream is connected.
- No claim is made about a 95% unborrowed merchant population.
- No live RBIH ULI participant count, API call volume or origination-cost saving is asserted.
- No lender has approved the synthetic model, offer ranking or sample KFS.
- No real UPI payment link is verified, sent or collected by the local demo.
- No automated supplier transfer or repayment sweep occurs.
- Docker Compose's PostgreSQL streaming standby is a local infrastructure demonstration, not a bank-grade HA design.

The most credible pitch is a narrow, measurable read-only pilot with an explicit route to assisted and then bounded automation.
