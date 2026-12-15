"""Merchant working-capital policy simulations and future integration contracts.

All settlement, lender, UPI and ULI outputs in this module are proposals or dry-run
calculations. No Paytm, NPCI, bank, lender or RBIH endpoint is called here.
"""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote

APPROVED_WHOLESALE_B2B_MCCS: dict[str, str] = {
    "5122": "Drugs, Drug Proprietaries & Pharma Wholesalers",
    "5045": "Computers, Peripherals & Electronics Wholesale",
    "5411": "Grocery, Grains & Kirana Wholesale Supply",
    "5137": "Apparel & Commercial Textile Distributors",
}

MULTI_BANK_SETTLEMENT_RAILS = {
    "HDFC": "@pthdfc",
    "AXIS": "@ptaxis",
    "SBI": "@ptsbi",
    "YES": "@ptyes",
}


def validate_npci_credit_line_purpose(
    supplier_mcc: str,
    sanctioned_purpose: str = "WORKING_CAPITAL_INVENTORY",
    supplier_gstin_valid: bool = True,
) -> dict[str, Any]:
    """
    Apply the demo lender's configurable end-use policy to a proposed supplier payment.
    This is an internal control example, not a claim that NPCI publishes this MCC allowlist.
    """
    mcc = (supplier_mcc or "").strip()
    mcc_ok = mcc in APPROVED_WHOLESALE_B2B_MCCS
    allowed = bool(mcc_ok and supplier_gstin_valid and sanctioned_purpose == "WORKING_CAPITAL_INVENTORY")
    return {
        "purpose_tag": sanctioned_purpose,
        "supplier_mcc": mcc,
        "mcc_description": APPROVED_WHOLESALE_B2B_MCCS.get(mcc, "UNAPPROVED_NON_INVENTORY_MCC"),
        "purpose_tag_compliant": allowed,
        "policy_source": "DEMO_LENDER_END_USE_POLICY",
        "regulatory_note": "Issuer, scheme and RBI restrictions must be configured by the regulated lender; this demo MCC list is not an NPCI-wide rule.",
        "rejection_reason": None if allowed else "Blocked: supplier MCC or GSTIN violates the configured working-capital end-use policy.",
    }


def route_paytm_split_settlement(
    *,
    daily_customer_inflow_inr: float,
    weekday_floor_p10_inr: float,
    active_loan_outstanding_inr: float,
    flex_sweep_pct: float = 8.0,
    partner_bank: str = "HDFC",
    lender_re_name: str = "Sample Partner RE C (Synthetic Offer)",
) -> dict[str, Any]:
    """
    Simulates a proposed split-settlement policy using sample bank/rail labels.
    It does not connect to Paytm, a bank, a lender collection account or settlement rails.
    A partner contract must define eligibility, authorization, settlement cut-offs, reversals
    and fees before any real allocation can be implemented.
    """
    rail = MULTI_BANK_SETTLEMENT_RAILS.get(partner_bank.upper(), "@pthdfc")
    shield_cutoff = round(0.45 * weekday_floor_p10_inr, 2)
    shield_active = daily_customer_inflow_inr < shield_cutoff

    if active_loan_outstanding_inr <= 0.0 or shield_active:
        lender_split = 0.0
    else:
        lender_split = round(min(active_loan_outstanding_inr, daily_customer_inflow_inr * (flex_sweep_pct / 100.0)), 2)

    merchant_split = round(max(0.0, daily_customer_inflow_inr - lender_split), 2)
    remaining_after = round(max(0.0, active_loan_outstanding_inr - lender_split), 2)

    return {
        "settlement_rail": f"SIMULATED_ROUTE_LABEL ({partner_bank.upper()} / {rail})",
        "simulation_only": True,
        "live_paytm_rail_connected": False,
        "ppbl_dependency": None,
        "daily_customer_inflow_inr": round(daily_customer_inflow_inr, 2),
        "slow_day_shield_cutoff_inr": shield_cutoff,
        "slow_day_shield_triggered": shield_active,
        "bounce_penalty_inr": 0.0,
        "splits": [
            {
                "destination": "MERCHANT_PRIMARY_BANK_ACCOUNT",
                "amount_inr": merchant_split,
                "share_pct": round((merchant_split / max(daily_customer_inflow_inr, 1.0)) * 100.0, 2),
            },
            {
                "destination": f"LENDER_RE_ESCROW ({lender_re_name})",
                "amount_inr": lender_split,
                "share_pct": round((lender_split / max(daily_customer_inflow_inr, 1.0)) * 100.0, 2),
            },
        ],
        "loan_outstanding_after_inr": remaining_after,
    }


def build_uli_origination_packet(
    *,
    merchant: dict[str, Any],
    invoice: dict[str, Any],
    underwriting: dict[str, Any],
    drawdown_inr: float,
) -> dict[str, Any]:
    """
    Build a consent-scoped document package for a future ULI/lender adapter.
    This function does not call RBIH ULI and makes no claim about lender counts or savings.
    """
    req_id = f"ULI-{uuid.uuid4().hex[:10].upper()}"
    return {
        "uli_gateway_version": "GALLA-ULI-ADAPTER-CONTRACT-v1",
        "submission_mode": "DOCUMENT_PACKAGE_ONLY",
        "live_rbi_uli_call": False,
        "integration_status": "NOT_CONNECTED",
        "uli_request_id": req_id,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "planned_data_sources_subject_to_partner_access": [
            "GSTIN / INVOICE VERIFICATION PROVIDER",
            "MERCHANT-AUTHORIZED SETTLEMENT HISTORY",
            "ACCOUNT AGGREGATOR DATA (ONLY WITH REQUIRED CONSENT AND APPROVAL)",
            "UDYAM REGISTRY LOOKUP (IF CONTRACTED AND PERMITTED)",
        ],
        "data_services_invoked": [],
        "borrower_pseudonym_hash": hashlib.sha256(str(merchant["merchant_id"]).encode()).hexdigest()[:16],
        "segment": merchant.get("segment", "KIRANA_WHOLESALE"),
        "predicted_pd": underwriting["predicted_pd"],
        "sample_p2m_share": merchant.get("p2m_share", 0.72),
        "sanctioned_purpose": "WORKING_CAPITAL_INVENTORY",
        "beneficiary_gstin": invoice.get("supplier_gstin", ""),
        "requested_drawdown_inr": round(drawdown_inr, 2),
        "external_checks_completed": [],
        "next_steps": [
            "Obtain merchant consent for each data source.",
            "Resolve the current ULI participant and API contract with RBIH.",
            "Submit through a contracted regulated-entity integration in its approved sandbox.",
        ],
    }


def build_collect_before_credit_action(
    *,
    merchant_vpa: str,
    merchant_name: str,
    overdue_counterparty: str,
    overdue_amount_inr: float,
    days_overdue: int,
    working_capital_gap_inr: float,
) -> dict[str, Any]:
    """Create an unverified UPI URI preview and a draft nudge; nothing is sent or collected."""
    safe_name = quote(merchant_name.split("(")[0].strip())
    note = quote(f"Overdue B2B invoice settlement ({days_overdue}d)")
    upi_link = f"upi://pay?pa={merchant_vpa}&pn={safe_name}&am={overdue_amount_inr:.2f}&cu=INR&tn={note}"
    reduced_gap = round(max(0.0, working_capital_gap_inr - overdue_amount_inr), 2)
    interest_saved_14d = round(min(working_capital_gap_inr, overdue_amount_inr) * (0.145 * 14.0 / 365.0 + 0.0035), 2)

    return {
        "strategy": "COLLECT_BEFORE_CREDIT_ZERO_INTEREST_FIRST",
        "overdue_buyer": overdue_counterparty,
        "days_overdue": days_overdue,
        "recoverable_inflow_inr": round(overdue_amount_inr, 2),
        "upi_payment_uri_preview": upi_link,
        "payment_link_status": "URI_PREVIEW_NOT_VERIFIED_OR_SENT",
        "whatsapp_polite_nudge_hi": (
            f"Namaste {overdue_counterparty}, aapka regular bill Rs.{overdue_amount_inr:,.0f} "
            f"{days_overdue} din se pending hai. Kripya is payment URI preview ko verify karke payment karein: {upi_link}"
        ),
        "gap_before_recovery_inr": round(working_capital_gap_inr, 2),
        "gap_after_recovery_inr": reduced_gap,
        "estimated_borrowing_cost_saved_inr": interest_saved_14d,
        "loan_completely_avoided": reduced_gap == 0.0 and working_capital_gap_inr > 0.0,
    }
