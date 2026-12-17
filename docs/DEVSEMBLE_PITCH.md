# Paytm Galla Autopilot (v9.0.0) - Idea Submission & Case Study

## 1. Team and Theme
- **Team:** Aliens (Shashank Tomar & Shashank Kumar)
- **Theme:** Credit: Grow the Book and the Segments (*Credit that shows up at the right moment* & *Credit for the merchant and micro-enterprise*)

## 2. Customer and Problem
Small and mid-sized retail storefronts (pharmacies, electronics dealers, wholesale kiranas) show steady daily UPI QR collections yet hit sudden 72-hour cash cliffs when recurring B2B buyers pay 4-5 days late right before a wholesale GST invoice's 1.8%-2.5% early-payment cash discount window closes (~28.6% annualized cost on a 30-day cycle). Today, four compounding failures break trust:
1. **Cash-Balance Illusion:** Visible app/bank balances hide upcoming supplier payables and pending settlement batches.
2. **Commingled UPI & Tax Anxiety:** Mixed personal/family/refund inflows inflate raw UPI receipts, triggering false GST panic (merchants reverting to cash) and adverse selection in cash-flow underwriting; meanwhile, merchants unknowingly risk crossing the 5% cash/bearer-cheque cliff under **Income Tax Act, 2025 Section 58** (6% vs. 8% deemed profit, Rs.3 Cr vs. Rs.2 Cr ceiling).
3. **Settlement Holds & Cyber-Cell Liens:** Payment-aggregator holds and BNSS 106 / NCRP liens lock operating funds without a structured release evidence checklist, while silent or counterfeit Soundboxes blur payment truth vs. bank UTR truth.
4. **Debt-First Rigid Loans & DLG Margin Pressure:** General-purpose merchant loans push lump sums into merchant bank accounts (creating end-use diversion) and deduct rigid flat daily installments (EDI) on slow/monsoon days, directly feeding the rising Q3 FY27 DLG costs disclosed in Paytm's Q2 FY27 earnings.

## 3. The Idea (and Why AI Is Core)
**Paytm Galla Autopilot** is a recovery-first merchant treasury OS and dual-display AI Soundbox "Munim" whose first instinct is *not* to lend. Its deterministic **Stage 0 to Stage 8** pipeline uses zero LLMs on financial state or identity checksums:
- **Stage 0 Hygiene & Encumbrance:** Strips commingled personal/self/refund noise before underwriting, preserves GST time-of-supply accuracy on PA holds, tracks Section 58's <=5% cash rule, and deducts held/lien funds from spendable liquidity.
- **Four-Truth Reconciliation & CADENCE:** Separates Payment Truth, Soundbox Alert Truth, Bank Settlement UTR Truth, and Credit Truth, while counterparty recurrence modeling detects overdue B2B buyers and upcoming distributor obligations before any PDF is uploaded.
- **14-Day Conformal Cash Cliff & Collect-Before-Credit:** Quantile GBDT + Temporal Conformal Prediction (`80.35%` synthetic out-of-time coverage) forecasts `P10/P50/P90` trajectories against a merchant-chosen cash buffer, nets recoverable 0%-interest buyer cash first via cadence-respecting reminders, and recommends closed-end direct-to-supplier financing only when verified cash discounts beat all-in credit cost (`0.8794` ROC-AUC, `2.04%` synthetic EL).
- **8-Gate Mandate, Anti-Collusion & RBI Compliance:** Enforces Ed25519 allowlist, official Mod-36 GSTIN checksum, SHA-256 duplicate blocking, portfolio loss guard, spend bounds, net-profit floor, `G7` 3-signal shell-GSTIN anti-collusion shield, and `G8` RBI DLD 2025 prohibition on DLG for revolving credit lines.

## 4. Market and Capture
- **Distribution Context:** Paytm Q2 FY27 disclosed **5.2 Cr** registered merchants, **1.64 Cr** subscription/device storefronts, **Rs.7.1 lakh Cr** quarterly merchant GMV, and **Rs.912 Cr** (+49% YoY) Financial Services revenue.
- **Target Segment & Illustrative Capture (Assumptions Pending Pilot Validation):** Focusing initially on an illustrative **10 lakh** high-frequency retail/wholesale storefronts with recurring GST payables, **10% opt-in adoption** (1,00,000 active stores) at Rs.85,000/month average closed-end invoice throughput represents Rs.10,200 Cr annual flow (~Rs.204 Cr/yr illustrative distribution take at 2% plus ~Rs.61.2 Cr/yr DLG loss reduction per 60 bps saved), with UPI MDR framed strictly as future upside.

## 5. Why Paytm
Paytm uniquely holds **1.64 Cr deployed Soundbox/EDC counters** (including dual-display AI Soundboxes), verified multi-bank settlement surfaces, capital-light partner RE lending rails, and internal merchant-lifecycle operations (ARMS). Standalone accounting apps lack verified settlement telemetry and lending rails; bureau-first NBFCs lack real-time counter inflows and counterparty cadence.

## 6. Regulatory and Partner Route
- Operates within Paytm's existing capital-light Lending Service Provider (LSP) model; zero new banking, NBFC, or wallet licences required.
- Contracted Regulated Entities (REs) via **RBIH ULI** (138 live lenders, 3.05 Cr Nov 2026 API calls) own KYC, underwriting, sanction, statutory KFS, cooling-off policy, and direct-to-supplier/direct-to-RE fund flows under **RBI Digital Lending Directions, 2025**.
- Discrete closed-end invoice drawdowns respect Chapter VI's ban on DLG for revolving facilities (`<= 5%` cap, 120-day invocation SLA, 7-working-day monthly disclosure).
- Built proactively for **DPDP Act** phased commencement (**May 13, 2027** for Sections 3-17) with itemized consent receipts and raw-file erasure previews.
- Public Paytm Split Settlement APIs are documented strictly for vendor/linked-account allocation; any variable repayment mandate is explicitly scoped as an RE-authorized direct-to-RE partner-bank contract.

## 7. First Pilot (Time-Consistent Two-Stage Gates)
- **Days 1-14 (Read-Only Shadow Mode):** Consented NCR/Jaipur Soundbox stores (`>= Rs.1.5L/mo` GMV) to calibrate empirical `P10-P90` coverage (`78%-83%`) and zero-UX-risk alert precision.
- **Days 15-45 (Live Assisted A/B | Observable Day-45 Pilot Gate):** `>= 18%` recovery/discount conversion AND **`7+ DPD Early Payment Default (EPD) < 2.0%`** (auto-rollback if `EPD > 2.5%`).
- **Day-120 Vintage Scale Gate:** **`90+ DPD Expected Loss < 3.5%`** (auto-rollback if `> 4.2%`, preserving an 80 bps buffer under RBI's 5.0% closed-end DLG cap).

## 8. What We Need
- 2 ML/Credit Engineers, 1 Distributed Payments Backend Engineer, 1 Paytm for Business Frontend/Soundbox Engineer, 1 Risk & Compliance Lead; consented shadow settlement/DPD history; 1-2 ULI-active anchor REs; and approved payment-link & Meta WhatsApp Business templates.
