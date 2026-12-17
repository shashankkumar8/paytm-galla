"""
Paytm Galla Autopilot v9.0 - On-Ground Merchant Hygiene,
Income Tax Act 2025 Section 58 Digital Shield & Hold/Lien Liquidity Guard.

Grounded in real Indian merchant pain points & 2025-2026 research:
  1. Mixed Personal/Business UPI Commingling & GST Notice Fear:
     Separates true taxable business turnover from exempt essentials, personal/family
     transfers, self-transfers, refunds and loans - preventing BOTH false GST panic
     (merchants reverting to cash) AND inflated cash-flow underwriting (adverse selection,
     arXiv:2508.05425v1 & arXiv:2510.16066v4 AI-BAAM).
  2. Income Tax Act, 2025 Section 58 (Effective 1 April 2026, FY 2026-27):
     Tracks the <=5% cash/bearer-cheque boundary unlocking the 6% (vs 8%) presumptive
     profit rate and the Rs.3 Cr (vs Rs.2 Cr) turnover ceiling ahead of the 15 March 2027
     single-instalment advance tax date.
  3. Settlement Holds, Cyber-Cell Chain Liens (BNSS 106 / NCRP) & Counterfeit Soundbox Audio:
     Isolates held/lien funds from spendable treasury liquidity and builds a structured
     72-hour Bona-Fide Merchant Release Pack (UTR + GST invoice + store proof).

Disclaimer: Deterministic prototype analytics and educational tax/hygiene working only.
Not chartered-accountant tax advice, legal representation, or live bank/NPCI verification.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

SELF_TRANSFER_KEYWORDS = re.compile(
    r"(?i)\b(self\s*account|self\s*transfer|own\s*account|savings\s*to\s*current|transfer\s*from\s*own|internal\s*transfer)\b"
)
PERSONAL_KEYWORDS = re.compile(
    r"(?i)\b(family\s*transfer|from\s*(mom|dad|papa|mummy|wife|husband|brother|sister|friend)|home\s*expense|pocket\s*money|personal\s*transfer|birthday\s*gift\s*from)\b"
)
LOAN_REFUND_KEYWORDS = re.compile(
    r"(?i)\b(loan\s*disbursal|emi\s*refund|distributor\s*refund|supplier\s*deposit\s*return|deposit\s*return|refund\s*credit|reversal|cashback|subsidy|\bloan\b)\b"
)
EXEMPT_GOODS_KEYWORDS = re.compile(
    r"(?i)\b(fresh\s*milk|fresh\s*paneer|paneer\s*fresh|vegetables?|fruits?|unbranded\s*grain|curd)\b"
)


def classify_commingled_upi_ledger(
    transactions: list[dict[str, Any]],
    *,
    business_type: str = "GOODS",
) -> dict[str, Any]:
    """
    Deterministically separate raw UPI/bank credits into clean underwriting & GST buckets
    (zero LLM calls). Keeps PA holds out of spendable liquidity/underwriting while
    preserving GST time-of-supply accuracy.
    """
    btype = (business_type or "GOODS").strip().upper()
    gst_threshold_inr = 20_00_000.0 if btype == "SERVICES" else 40_00_000.0

    buckets: dict[str, float] = {
        "TAXABLE_BUSINESS_SALE": 0.0,
        "EXEMPT_ESSENTIAL_SALE": 0.0,
        "PERSONAL_FAMILY_TRANSFER": 0.0,
        "SELF_ACCOUNT_TRANSFER": 0.0,
        "LOAN_OR_REFUND_NON_TURNOVER": 0.0,
        "HOLD_OR_CYBER_LIEN_FROZEN": 0.0,
    }
    classified_rows: list[dict[str, Any]] = []

    for tx in transactions:
        amt = round(max(0.0, float(tx.get("amount_inr", 0.0))), 2)
        desc = str(tx.get("description", "")).strip()
        channel = str(tx.get("channel", "UPI_QR")).upper()
        hold_flag = bool(tx.get("under_hold_or_lien", False))

        if hold_flag:
            cat = "HOLD_OR_CYBER_LIEN_FROZEN"
            counts_for_gst = True
            counts_for_underwriting = False
            reason = "Excluded from spendable liquidity & credit underwriting until hold/lien clears; commercial sale still counts for GST supply."
        elif SELF_TRANSFER_KEYWORDS.search(desc):
            cat = "SELF_ACCOUNT_TRANSFER"
            counts_for_gst = False
            counts_for_underwriting = False
            reason = "Own-account transfer is neither GST supply nor business sales."
        elif PERSONAL_KEYWORDS.search(desc) or (channel == "UPI_P2P" and re.search(r"(?i)\b(family|friend|home)\b", desc)):
            cat = "PERSONAL_FAMILY_TRANSFER"
            counts_for_gst = False
            counts_for_underwriting = False
            reason = "Personal/family receipt commingled into merchant UPI; excluded."
        elif LOAN_REFUND_KEYWORDS.search(desc):
            cat = "LOAN_OR_REFUND_NON_TURNOVER"
            counts_for_gst = False
            counts_for_underwriting = False
            reason = "Loan disbursal, refund, or deposit return is non-turnover."
        elif EXEMPT_GOODS_KEYWORDS.search(desc):
            cat = "EXEMPT_ESSENTIAL_SALE"
            counts_for_gst = True
            counts_for_underwriting = True
            reason = "Exempt essential goods (counts in aggregate turnover, zero GST rate)."
        else:
            cat = "TAXABLE_BUSINESS_SALE"
            counts_for_gst = True
            counts_for_underwriting = True
            reason = "Verified commercial storefront sale."

        buckets[cat] = round(buckets[cat] + amt, 2)
        classified_rows.append({
            "txn_id": str(tx.get("txn_id", "TXN")),
            "amount_inr": amt,
            "channel": channel,
            "description": desc,
            "category": cat,
            "counts_for_gst_turnover": counts_for_gst,
            "counts_for_underwriting": counts_for_underwriting,
            "reason": reason,
        })

    raw_total = round(sum(buckets.values()), 2)
    clean_business_sales = round(buckets["TAXABLE_BUSINESS_SALE"] + buckets["EXEMPT_ESSENTIAL_SALE"], 2)
    gst_supply_turnover = round(clean_business_sales + buckets["HOLD_OR_CYBER_LIEN_FROZEN"], 2)
    non_business_noise = round(
        buckets["PERSONAL_FAMILY_TRANSFER"]
        + buckets["SELF_ACCOUNT_TRANSFER"]
        + buckets["LOAN_OR_REFUND_NON_TURNOVER"],
        2,
    )
    inflation_pct = round((non_business_noise / max(clean_business_sales, 1.0)) * 100.0, 2) if clean_business_sales > 0 else 0.0
    only_exempt_goods = (
        buckets["EXEMPT_ESSENTIAL_SALE"] > 0
        and buckets["TAXABLE_BUSINESS_SALE"] == 0
        and buckets["HOLD_OR_CYBER_LIEN_FROZEN"] == 0
    )

    return {
        "business_type": btype,
        "gst_registration_threshold_inr": gst_threshold_inr,
        "raw_total_upi_credits_inr": raw_total,
        "clean_underwriting_revenue_inr": clean_business_sales,
        "gst_supply_turnover_inr": gst_supply_turnover,
        "taxable_business_sales_inr": buckets["TAXABLE_BUSINESS_SALE"],
        "exempt_essential_sales_inr": buckets["EXEMPT_ESSENTIAL_SALE"],
        "non_turnover_commingled_noise_inr": non_business_noise,
        "frozen_hold_or_lien_inr": buckets["HOLD_OR_CYBER_LIEN_FROZEN"],
        "raw_vs_clean_inflation_pct": inflation_pct,
        "raw_exceeds_gst_threshold": raw_total > gst_threshold_inr,
        "clean_exceeds_gst_threshold": (not only_exempt_goods) and (gst_supply_turnover > gst_threshold_inr),
        "false_gst_panic_prevented": (raw_total > gst_threshold_inr) and (gst_supply_turnover <= gst_threshold_inr),
        "underwriting_over_lending_prevented": non_business_noise > 0.0,
        "buckets": buckets,
        "rows": classified_rows,
        "advisory_disclaimer": "Educational turnover reconciliation preview only; confirm GST filings with a Chartered Accountant.",
    }


def evaluate_section58_digital_shield(
    *,
    annual_digital_receipts_inr: float,
    annual_cash_receipts_inr: float,
    annual_bearer_cheque_inr: float = 0.0,
    marginal_tax_rate_pct: float = 20.0,
) -> dict[str, Any]:
    """
    Income Tax Act, 2025 - Section 58 Presumptive Taxation Tracker (FY 2026-27 onwards):
      - Digital banking/UPI receipts: 6% deemed profit vs 8% on cash receipts.
      - Turnover ceiling jumps from Rs.2 Cr to Rs.3 Cr if (cash + bearer cheques) <= 5% of total receipts.
      - Early warning triggers at >4.0% cash share; explicitly flags receipts exceeding Rs.3 Cr or Rs.0.
      - 100% advance tax single instalment due by 15 March 2027.
    """
    dig = round(max(0.0, float(annual_digital_receipts_inr)), 2)
    cash = round(max(0.0, float(annual_cash_receipts_inr)), 2)
    bearer = round(max(0.0, float(annual_bearer_cheque_inr)), 2)
    effective_cash = round(cash + bearer, 2)
    total = round(dig + effective_cash, 2)

    digital_share_pct = round((dig / total) * 100.0, 2) if total > 0 else 0.0
    cash_share_pct = round((effective_cash / total) * 100.0, 2) if total > 0 else 0.0
    qualifies_3cr_limit = total > 0 and cash_share_pct <= 5.0
    applicable_ceiling_inr = 3_00_00_000.0 if qualifies_3cr_limit else 2_00_00_000.0
    within_ceiling = total <= applicable_ceiling_inr

    deemed_profit_actual = round(dig * 0.06 + effective_cash * 0.08, 2)
    deemed_profit_all_cash = round(total * 0.08, 2)
    deemed_profit_saved = round(max(0.0, deemed_profit_all_cash - deemed_profit_actual), 2)
    est_tax_saved = round(deemed_profit_saved * (max(0.0, float(marginal_tax_rate_pct)) / 100.0), 2)

    if total == 0.0:
        status = "NO_RECEIPTS_RECORDED"
        warning = "Enter annual digital and cash receipts to evaluate Section 58 presumptive eligibility."
    elif cash_share_pct > 5.0:
        status = "CEILING_DROPPED_TO_2CR"
        warning = (
            f"Cash + bearer cheques ({cash_share_pct:.2f}%) exceeded 5%. Section 58 presumptive limit "
            "drops from Rs.3 Cr to Rs.2 Cr; tax audit applies if turnover exceeds Rs.2 Cr."
        )
    elif not within_ceiling:
        status = "EXCEEDS_3CR_PRESUMPTIVE_CEILING"
        warning = (
            f"Annual receipts (Rs.{total:,.0f}) exceed the Rs.3 Cr Section 58 presumptive ceiling. "
            "Regular books of accounts and tax audit rules apply."
        )
    elif cash_share_pct > 4.0:
        status = "EARLY_WARNING_NEAR_5PCT_CLIFF"
        warning = (
            f"Cash + bearer cheques at {cash_share_pct:.2f}% (above 4% early-warning line). "
            "Keep new sales on Paytm UPI QR to preserve the Rs.3 Cr limit and 6% rate."
        )
    else:
        status = "OPTIMAL_6PCT_3CR_ELIGIBLE"
        warning = (
            f"Digital share is {digital_share_pct:.2f}% (>=95%). Eligible for 6% deemed profit on digital "
            "receipts (received by ITR due date) and the Rs.3 Cr Section 58 ceiling."
        )

    return {
        "law_reference": "Income-tax Act, 2025 - Section 58 (effective 1 April 2026, FY 2026-27)",
        "advance_tax_single_instalment_due": "2027-03-15",
        "total_annual_receipts_inr": total,
        "digital_receipts_inr": dig,
        "effective_cash_including_bearer_cheques_inr": effective_cash,
        "digital_share_pct": digital_share_pct,
        "cash_share_pct": cash_share_pct,
        "qualifies_for_3cr_ceiling": qualifies_3cr_limit,
        "applicable_turnover_ceiling_inr": applicable_ceiling_inr,
        "within_presumptive_ceiling": within_ceiling,
        "deemed_profit_under_sec58_inr": deemed_profit_actual,
        "deemed_profit_if_cash_8pct_inr": deemed_profit_all_cash,
        "deemed_profit_reduction_inr": deemed_profit_saved,
        "estimated_annual_tax_saved_inr": est_tax_saved,
        "status": status,
        "merchant_guidance": warning,
        "advisory_disclaimer": "Illustrative Section 58 calculation only; verify final ITR-4 eligibility and 5-year lock-in with a CA.",
    }


def evaluate_hold_lien_and_audio_guard(
    *,
    settled_bank_cash_inr: float,
    aggregator_review_hold_inr: float = 0.0,
    cyber_cell_lien_inr: float = 0.0,
    disputed_txn_utr: str = "",
    soundbox_audio_played: bool = False,
    switch_utr_confirmed: bool = True,
    hold_reason: str = "NONE",
) -> dict[str, Any]:
    bank_cash = round(max(0.0, float(settled_bank_cash_inr)), 2)
    agg_hold = round(max(0.0, float(aggregator_review_hold_inr)), 2)
    cyber_lien = round(max(0.0, float(cyber_cell_lien_inr)), 2)
    total_locked = round(agg_hold + cyber_lien, 2)
    truly_spendable = round(max(0.0, bank_cash - total_locked), 2)
    lien_shortfall = round(max(0.0, total_locked - bank_cash), 2)
    counterfeit_audio_alert = bool(soundbox_audio_played and not switch_utr_confirmed)

    checklist: list[dict[str, str]] = []
    if agg_hold > 0:
        checklist.extend([
            {"item": "GST Invoice / Counter Bill for Disputed Ticket", "owner": "Merchant", "purpose": "Proves bona-fide commercial sale (resolves RuPay CC / PA review hold)."},
            {"item": "Storefront Geo-Tagged Photo + Business Proof", "owner": "Merchant / Field Ops", "purpose": "Satisfies RBI Master Direction on Payment Aggregators ongoing due diligence."},
            {"item": "30-Day Settlement & Refund History Export", "owner": "Galla Export", "purpose": "Shows clean historical ticket distribution and low chargeback ratio."},
        ])
    if cyber_lien > 0:
        checklist.extend([
            {"item": "Written Lien Notice (Authority, Crime/NCRP No., Disputed Amount)", "owner": "Bank Nodal Officer", "purpose": "Enables targeted disputed-amount lien request instead of full-account debit freeze."},
            {"item": "Bona-Fide Payee Goods-Delivery Proof + Matching UTR Timeline", "owner": "Merchant + Galla Audit", "purpose": "Establishes innocent-recipient commercial defence under BNSS 106 / NCRP review."},
        ])
    if counterfeit_audio_alert:
        checklist.append({
            "item": "Verify Authoritative Payment Status Before Releasing Goods",
            "owner": "Merchant Counter",
            "purpose": "Audio announced without switch UTR confirmation - possible counterfeit speaker or replay spoof.",
        })

    return {
        "evaluated_utc": datetime.now(timezone.utc).isoformat(),
        "settled_bank_cash_inr": bank_cash,
        "aggregator_review_hold_inr": agg_hold,
        "cyber_cell_lien_inr": cyber_lien,
        "total_encumbered_inr": total_locked,
        "truly_spendable_cash_inr": truly_spendable,
        "encumbrance_exceeds_balance": lien_shortfall > 0.0,
        "lien_shortfall_inr": lien_shortfall,
        "counterfeit_soundbox_audio_suspected": counterfeit_audio_alert,
        "hold_reason": hold_reason,
        "disputed_txn_utr": disputed_txn_utr,
        "release_pack_72h_checklist": checklist,
        "legal_note": "RBI Ombudsman covers banks/NBFCs (not non-bank PAs directly); preserve written tickets and UTR records first.",
    }


def sample_commingled_transactions(merchant_id: str = "M0000") -> list[dict[str, Any]]:
    """Realistic annual-scaled sample showing why raw UPI receipts != GST turnover or clean credit revenue."""
    return [
        {"txn_id": f"{merchant_id}-U1", "amount_inr": 2650000.0, "channel": "UPI_QR", "description": "Counter pharmacy & medicine retail sales (annualized sample)"},
        {"txn_id": f"{merchant_id}-U2", "amount_inr": 480000.0, "channel": "UPI_QR", "description": "Exempt fresh milk and essential dairy counter sales"},
        {"txn_id": f"{merchant_id}-U3", "amount_inr": 620000.0, "channel": "UPI_P2P", "description": "Family transfer from brother and home expense reimbursement"},
        {"txn_id": f"{merchant_id}-U4", "amount_inr": 390000.0, "channel": "IMPS", "description": "Self account transfer from savings to current account"},
        {"txn_id": f"{merchant_id}-U5", "amount_inr": 240000.0, "channel": "NEFT", "description": "Supplier deposit return and distributor refund credit"},
        {"txn_id": f"{merchant_id}-U6", "amount_inr": 36000.0, "channel": "RUPAY_CC_UPI", "description": "High-ticket counter sale under PA review hold", "under_hold_or_lien": True},
    ]
