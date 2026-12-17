# Galla - judge-facing product story and live demo

## Positioning

**Galla is an evidence-first merchant treasury decision layer.** It helps small businesses see a cash gap early, recover money already owed, understand the economics of a supplier invoice, and prepare a bounded next action. It does not start by selling a loan.

The core loop is:

**Detect → Recover → Forecast → Compare → Authorize → Reconcile**

Galla is an independent prototype concept. It is not an official Paytm product, and the current build uses synthetic merchant data, local fixture invoices and sandbox adapters.

## The lead merchant story

Use the bundled pharmacy example because the invoice and buyer-cadence data make the entire flow reproducible. The engine itself is intended to be horizontal across pharmacies, electronics retailers, kirana wholesalers, auto-parts shops and other businesses with recurring buyer inflows and supplier obligations.

The sample backend returns these values for merchant `M0000`:

- An expected ₹38,000 recurring buyer inflow from City Clinic & Nursing Home is marked five days overdue by the cadence heuristic.
- The collect-before-credit endpoint estimates a modeled cash gap of ₹64,884 before collection and ₹26,884 after collecting the ₹38,000 receivable. It does **not** claim the receivable has been collected.
- The bundled Metro Pharma Distributors invoice is ₹169,176, due 19 December 2026, with a 2% early-payment window and ₹3,383.52 modeled discount savings.
- Invoice-backed forecasting reports a ₹66,811.77 working-capital gap for the fixture scenario. The P10/P50 paths are modeled forecast ranges, not guaranteed balances.
- On the full unrecovered gap principal (**₹66,811.77** for 14 days at 15.64% p.a. + 0.35% fee), the leading synthetic closed-end offer models **₹400.80 interest + ₹233.84 fee = ₹634.64 total credit cost** (24.77% all-in KFS APR) and **₹2,748.88 net benefit** (₹3,383.52 discount - ₹634.64 cost). After collecting ₹38,000 from the overdue buyer, the residual principal drops to **₹28,811.77**, cutting modeled cost to **₹273.68** (₹172.84 interest + ₹100.84 fee) and lifting net benefit to **₹3,109.84**. These are synthetic scenario outputs, not real lender offers or sanctions.

These values are scenario outputs. They are not merchant outcomes, observed Paytm portfolio performance or product promises.

## 5-minute live demo script

### 1. Open the merchant command centre - 40 seconds

Say: “A merchant can have sales and still not have cash on the day a wholesaler's bill is due. Galla begins by showing what is already owed to the merchant, not by placing a loan offer in front of them.”

Point to the overdue buyer card and the next supplier obligation. Call out that data is synthetic and sourced from the local demo API.

### 2. Recover before borrowing - 50 seconds

Open **Collections**. Show the five-day overdue cadence signal, the ₹38,000 receivable, and the modeled funding-gap reduction if it is successfully collected. Click **Prepare buyer reminder** and copy the draft.

Say: “This is a draft, not a message sent. The UPI URI is a preview; the VPA is not verified and payment is not confirmed. In a Paytm pilot, link creation and delivery status would come from approved Paytm/Meta contracts, and successful collection would require a verified callback.”

### 3. Prove document evidence and cash impact - 70 seconds

Open **Supplier bills** and load the bundled sample pharmacy invoice. Show supplier name, GSTIN checksum, invoice number, due date, duplicate fingerprint result, discount amount and the 14-day forecast. Explain that P10 is the conservative view and P50 is the median modeled path.

Say: “We don't ask the merchant to estimate the shortfall manually. The invoice is the evidence that changes the forecast.”

### 4. Compare the economics - 50 seconds

Show the synthetic lender scenarios. Compare discount savings with total financing cost, not just the drawdown amount. Explain the mandate floor and why a negative or insufficient net benefit should be blocked.

Say: “Credit is a conditional last resort. A real regulated lender owns eligibility, sanction, statutory KFS and disbursal. Galla only prepares a sandbox decision preview today.”

### 5. Run the backend decision cycle - 55 seconds

Return to **Overview** and click **Run 3-case decision cycle**. Explain the three backend cases:

1. A passing evidence case creates a sandbox supplier-instruction preview.
2. A repeated invoice is blocked by the duplicate-financing guard.
3. An unallowlisted or invalid supplier is blocked by policy gates.

Point to explicit `financial_execution_performed=false` / `real_funds_moved=false` outcomes.

### 6. Close on Paytm fit - 55 seconds

Say: “We are not proposing to replace Paytm payments or its settlement rails. Paytm already has merchant acceptance surfaces such as QR, Soundbox and payment links, and has settlement products. Galla proposes a merchant-consented decision layer on top of approved data and partner contracts.”

Use the **Settlement guard** page to explain the product boundary: public Paytm Split Settlement documentation describes order-level allocation to onboarded linked accounts/vendors and reconciliation. The reserve/sweep simulation here is separate and hypothetical; it is not a claim that Split Settlement is a loan-repayment API.

Then propose a read-only shadow pilot, with success measured by forecast quality, recovered receivables, avoided unnecessary borrowing, merchant comprehension, dispute rates, and reconciliation correctness.

## Why this is useful to Paytm

1. **Merchant retention and engagement:** turn payment acceptance history into a useful daily cashflow workflow, rather than another isolated analytics page.
2. **Better-quality financial-services distribution:** surface a need only when there is invoice evidence and a modeled gap; allow a contracted regulated entity to decide whether a suitable product exists.
3. **More compliant collection behaviour:** keep merchant communication tied to consent, approved channels and delivery/collection callbacks; do not encourage QR avoidance.
4. **Operational trust:** expose the reason for each decision, the evidence used, the guardrails applied and the status of every partner interaction.

These are business hypotheses to validate in a pilot, not guaranteed uplift or revenue outcomes.

## Pilot proposal

- **Stage 1 - read-only shadow mode:** one agreed merchant segment, merchant-authorized settlement history and synthetic/consented invoice intake; no live credit offer or payment instruction. Score cash-cliff accuracy and alert usefulness.
- **Stage 2 - assisted workflow:** merchant-reviewed reminders and verified Paytm payment links; reconcile successful collections using partner callbacks.
- **Stage 3 - RE-led offers (Days 15-45 Pilot Gate):** current lender terms, explicit APR/fee/tenor display, RE-owned KFS and direct-to-beneficiary lender disbursal. Observable Day-45 gate: `>= 18%` recovery/discount conversion AND `7+ DPD Early Payment Default (EPD) < 2.0%` (auto-rollback if `EPD > 2.5%`). Day-120 Vintage Scale Gate: `90+ DPD Expected Loss < 3.5%` (auto-rollback if `> 4.2%`, maintaining an 80 bps buffer under RBI's 5.0% closed-end DLG cap).
- **Stage 4 - bounded operations:** only after risk, legal, security and reconciliation approval; maker-checker and low limits before any automation expansion.

## Judge Q&A guardrails

**Is this a Paytm product today?** No. It is an independent prototype and an integration proposal.

**Is Soundbox data connected?** No. Sample merchant histories are used. A real pilot needs an approved merchant-authorized feed.

**Is the buyer payment reminder sent?** No. The UI prepares a draft; no live message is sent by this demo.

**Is the UPI URI verified?** No. It is explicitly a URI preview only.

**Does it disburse a loan?** No. It creates a sandbox supplier-instruction preview. A contracted regulated entity must perform checks, sanction and payment execution.

**Is the KFS legally issued?** No. It is a prototype disclosure preview; only the RE can issue the statutory KFS.

**Does Paytm Split Settlement perform the simulated loan sweep?** No. The public product documentation covers eligible order-level splits to onboarded accounts/vendors and reconciliation. The demo's repayment reserve calculation is a separate hypothesis.

**Will it definitely win?** No one can guarantee a competition outcome. The strongest approach is to show a reproducible problem, working backend evidence, honest integration boundaries and a credible low-risk pilot.
