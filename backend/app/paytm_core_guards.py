"""
Paytm Galla Autopilot v7.0 - Core Domain Guards & Human-Mind Treasury Layer.

Implements strictly grounded, deterministic fintech invariants:
  1. RBI Digital Lending Directions, 2025 (Chapter VI):
     Blocks DLG coverage on REVOLVING_CREDIT_LINE; permits <=5% frozen DLG set strictly on
     discrete CLOSED_END_INVOICE_DRAWDOWN facilities (120-day invocation SLA, 7-working-day disclosure).
  2. Four Separated Truth Domains:
     Payment Truth | Soundbox Device Truth | Settlement UTR Truth | Credit/Invoice Truth.
     Missing Soundbox audio never marks a payment failed; only SETTLED_UTR cash is spendable.
  3. 3-Signal Anti-Collusion / Shell-GSTIN Shield:
     Official Mod-36 GSTIN + SHA-256 duplicate fingerprint + CADENCE historical supplier recurrence
     + invoice ticket-size outlier detection.
  4. Real Paytm SplitSettlementInfo / splitRefundInfo Contract Adapter:
     Matches Paytm PG documented POST_TXN / feePercentage / splitRefundInfo schema strictly
     with explicit RBI DLD 2025 direct-to-RE repayment boundary disclaimer.
  5. Versioned NPCI UPI MDR Policy Engine:
     Defaults to CURRENT_ZERO_MDR (reflecting NPCI Oct 13, 2026 deferral pending fresh notice)
     and models PROPOSED_SEP2026_0_4_PCT purely as upside / future-ready configuration.
  6. Human-Mind Behavioral Munim Layer:
     Cash-Balance Illusion Breaker, Zero-Debt-First Recovery Sequencing, and Daily Alert-Fatigue Cap.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any

from .invoice_parser import validate_gstin

ALLOWED_CONCESSIONAL_FLAT5_MCCS = {"4900", "5541", "5542", "4111", "4814"}


def validate_dlg_facility_structure(
    *,
    facility_type: str,
    requested_dlg_cover_pct: float,
    tenor_days: int = 14,
    invocation_sla_days: int = 120,
    monthly_disclosure_working_days: int = 7,
) -> dict[str, Any]:
    """
    Enforce RBI Digital Lending Directions, 2025 Chapter VI DLG boundaries:
      - REVOLVING_CREDIT_LINE -> DLG is expressly PROHIBITED (must be 0.0%).
      - CLOSED_END_INVOICE_DRAWDOWN -> DLG allowed up to 5.0% inside a fixed frozen set,
        invocation within 120 days of default, monthly disclosure within 7 working days.
    """
    ftype = (facility_type or "").strip().upper()
    violations: list[str] = []

    if ftype == "REVOLVING_CREDIT_LINE":
        if requested_dlg_cover_pct > 0.0:
            violations.append(
                "PROHIBITED_BY_RBI_DLD_2025_CH_VI: DLG arrangements are banned on revolving digital credit facilities."
            )
    elif ftype == "CLOSED_END_INVOICE_DRAWDOWN":
        if requested_dlg_cover_pct > 5.0:
            violations.append(
                f"DLG_CAP_EXCEEDED: Requested {requested_dlg_cover_pct:.2f}% exceeds RBI 5.0% portfolio ceiling."
            )
        if not (1 <= tenor_days <= 90):
            violations.append("TENOR_OUT_OF_RANGE: Closed-end invoice drawdown tenor must be 1-90 days.")
        if invocation_sla_days > 120:
            violations.append("INVOCATION_SLA_EXCEEDED: DLG must be invoked within 120 days of default.")
        if monthly_disclosure_working_days > 7:
            violations.append("DISCLOSURE_SLA_EXCEEDED: Monthly DLG disclosure due within 7 working days of month-end.")
    else:
        violations.append(f"UNKNOWN_FACILITY_TYPE: '{ftype}' (use CLOSED_END_INVOICE_DRAWDOWN or REVOLVING_CREDIT_LINE).")

    return {
        "facility_type": ftype,
        "requested_dlg_cover_pct": round(float(requested_dlg_cover_pct), 2),
        "tenor_days": int(tenor_days),
        "compliant": len(violations) == 0,
        "decision": "APPROVED_POLICY_BOUND" if not violations else "BLOCKED_REGULATORY_VIOLATION",
        "violations": violations,
        "rbi_reference": "Reserve Bank of India (Digital Lending) Directions, 2025 - Chapter VI (DLG)",
    }


def evaluate_four_truth_domains(
    events: list[dict[str, Any]],
    settled_opening_bank_cash_inr: float,
) -> dict[str, Any]:
    """
    Separate four distinct operational truths so missing Soundbox audio or pending UTRs
    never corrupt authoritative financial balances or trigger false cash-cliff alerts.
    """
    payment_truth_success_inr = 0.0
    payment_truth_pending_inr = 0.0
    payment_truth_failed_inr = 0.0
    soundbox_silent_on_success_count = 0
    soundbox_forged_mismatch_count = 0
    settlement_confirmed_utr_inr = 0.0
    settlement_batch_pending_inr = 0.0
    reconciled_rows: list[dict[str, Any]] = []

    for ev in events:
        amt = round(float(ev.get("amount_inr", 0.0)), 2)
        p_status = str(ev.get("payment_status", "PENDING")).upper()
        sb_ack = bool(ev.get("soundbox_ack_received", False))
        s_status = str(ev.get("settlement_status", "BATCH_PENDING")).upper()
        utr = str(ev.get("utr", "")).strip()

        action_note = "OK"
        if p_status == "SUCCESS":
            payment_truth_success_inr += amt
            if not sb_ack:
                soundbox_silent_on_success_count += 1
                action_note = "SOUNDBOX_SILENT_BUT_PAYMENT_SUCCESS_DO_NOT_RECOLLECT"
            if s_status == "SETTLED_UTR" and utr:
                settlement_confirmed_utr_inr += amt
            else:
                settlement_batch_pending_inr += amt
        elif p_status == "PENDING":
            payment_truth_pending_inr += amt
            if sb_ack:
                soundbox_forged_mismatch_count += 1
                action_note = "DEVICE_ACK_WITHOUT_AUTHORITATIVE_SUCCESS_QUARANTINE"
        else:
            payment_truth_failed_inr += amt
            if sb_ack:
                soundbox_forged_mismatch_count += 1
                action_note = "SPOOFED_OR_STALE_AUDIO_PAYMENT_FAILED"

        reconciled_rows.append({
            "txn_ref": str(ev.get("txn_ref", "TXN")),
            "amount_inr": amt,
            "payment_truth": p_status,
            "device_soundbox_ack": sb_ack,
            "settlement_truth": "SETTLED_UTR" if (p_status == "SUCCESS" and s_status == "SETTLED_UTR" and utr) else s_status,
            "spendable_today": p_status == "SUCCESS" and s_status == "SETTLED_UTR" and bool(utr),
            "guidance": action_note,
        })

    spendable_treasury_cash = round(float(settled_opening_bank_cash_inr) + settlement_confirmed_utr_inr, 2)
    return {
        "truth_domains": {
            "payment_truth_success_inr": round(payment_truth_success_inr, 2),
            "payment_truth_pending_inr": round(payment_truth_pending_inr, 2),
            "payment_truth_failed_inr": round(payment_truth_failed_inr, 2),
            "device_soundbox_silent_on_success": soundbox_silent_on_success_count,
            "device_unverified_audio_mismatches": soundbox_forged_mismatch_count,
            "settlement_confirmed_utr_inr": round(settlement_confirmed_utr_inr, 2),
            "settlement_batch_pending_inr": round(settlement_batch_pending_inr, 2),
        },
        "spendable_treasury_cash_inr": spendable_treasury_cash,
        "unsettled_excluded_from_credit_basis_inr": round(settlement_batch_pending_inr + payment_truth_pending_inr, 2),
        "invariant_soundbox_never_mutates_ledger": True,
        "rows": reconciled_rows,
    }


def evaluate_supplier_collusion_risk(
    *,
    supplier_gstin: str,
    invoice_no: str,
    invoice_amount_inr: float,
    observed_past_payouts: int,
    days_since_first_seen: int,
    historical_avg_invoice_inr: float,
    seen_duplicate_fingerprints: set[str] | None = None,
) -> dict[str, Any]:
    """
    3-Signal Anti-Collusion / Shell-GSTIN Friendly-Fraud Shield:
      Blocks autonomous autopay on brand-new shell GSTINs, duplicate cross-merchant replays,
      or extreme invoice-amount spikes (>2.5x historical supplier average).
    """
    gcheck = validate_gstin(supplier_gstin)
    fp = hashlib.sha256(f"{supplier_gstin.strip().upper()}|{invoice_no.strip().upper()}|{round(invoice_amount_inr, 2):.2f}".encode()).hexdigest()
    is_dup = bool(seen_duplicate_fingerprints and fp in seen_duplicate_fingerprints)
    cadence_established = observed_past_payouts >= 2 and days_since_first_seen >= 21
    ratio = round(invoice_amount_inr / max(historical_avg_invoice_inr, 1.0), 2) if historical_avg_invoice_inr > 0 else 99.0
    is_amount_outlier = cadence_established and ratio > 2.5

    flags: list[str] = []
    if not gcheck["fully_valid"]:
        flags.append("INVALID_MOD36_GSTIN")
    if is_dup:
        flags.append("CROSS_MERCHANT_DUPLICATE_FINGERPRINT")
    if not cadence_established:
        flags.append("UNESTABLISHED_SUPPLIER_CADENCE_SHELL_RISK")
    if is_amount_outlier:
        flags.append(f"INVOICE_OUTLIER_{ratio}X_HISTORICAL_AVG")

    if not gcheck["fully_valid"] or is_dup:
        decision = "HARD_BLOCK"
        autopay_allowed = False
    elif not cadence_established or is_amount_outlier:
        decision = "HUMAN_KYB_REVIEW_REQUIRED"
        autopay_allowed = False
    else:
        decision = "VERIFIED_FOR_SCOPED_AUTOPAY"
        autopay_allowed = True

    return {
        "decision": decision,
        "autopay_allowed": autopay_allowed,
        "gstin_mod36_valid": gcheck["fully_valid"],
        "duplicate_fingerprint_hit": is_dup,
        "cadence_established": cadence_established,
        "historical_ticket_ratio": ratio,
        "fingerprint_sha256": fp,
        "flags": flags,
    }


def build_paytm_split_instruction_contract(
    *,
    parent_mid: str,
    order_id: str,
    vendor_child_mid: str,
    gross_order_inr: float,
    vendor_share_pct: float,
    fee_percentage_from_vendor: float = 0.0,
    post_txn_timeout_days: int = 3,
    refund_amount_inr: float | None = None,
) -> dict[str, Any]:
    """
    Construct the exact documented Paytm Split Settlement API payload shape
    (`SplitSettlementInfo` + optional `splitRefundInfo`), strictly framed for
    merchant/vendor/branch payouts - NOT an LSP-controlled loan repayment sweep!
    """
    clamped_pct = max(0.0, min(100.0, float(vendor_share_pct)))
    vendor_amt = round(gross_order_inr * (clamped_pct / 100.0), 2)
    parent_amt = round(gross_order_inr - vendor_amt, 2)

    contract: dict[str, Any] = {
        "contract_mode": "DRY_RUN_PAYTM_SPLIT_SCHEMA",
        "live_api_called": False,
        "rbi_dld_boundary_note": (
            "Paytm Split Settlement distributes marketplace/vendor/branch payouts. "
            "Under RBI Digital Lending Directions 2025, loan repayments must flow directly "
            "to the Regulated Entity (RE) bank account via RE-authorized debit mandate, "
            "never through an LSP-controlled pool account."
        ),
        "lsp_pool_passthrough": False,
        "initiate_transaction_split": {
            "mid": parent_mid,
            "orderId": order_id,
            "splitType": "POST_TXN",
            "postTxnSplitTimeout": str(post_txn_timeout_days),
            "txnAmount": {"value": f"{gross_order_inr:.2f}", "currency": "INR"},
            "splitSettlementInfo": {
                "splitMethod": "PERCENTAGE",
                "splitInfo": [
                    {
                        "mid": vendor_child_mid,
                        "percentage": f"{clamped_pct:.2f}",
                        "amount": {"currency": "INR", "value": f"{vendor_amt:.2f}"},
                        "feePercentage": f"{max(0.0, min(100.0, fee_percentage_from_vendor)):.2f}",
                    }
                ],
                "parentResidualInr": f"{parent_amt:.2f}",
            },
        },
    }
    if refund_amount_inr is not None and refund_amount_inr > 0:
        v_ref = round(min(refund_amount_inr, vendor_amt) * (clamped_pct / 100.0), 2)
        contract["split_refund_payload"] = {
            "mid": parent_mid,
            "orderId": order_id,
            "txnType": "REFUND",
            "refundAmount": f"{refund_amount_inr:.2f}",
            "splitRefundInfo": {
                "splitMethod": "AMOUNT",
                "splitInfo": [
                    {"mid": vendor_child_mid, "amount": {"currency": "INR", "value": f"{v_ref:.2f}"}}
                ],
            },
        }
    return contract


def evaluate_versioned_upi_mdr(
    *,
    ticket_inr: float,
    policy_mode: str = "CURRENT_ZERO_MDR",
    is_p2pm_exempt: bool = False,
    mcc: str = "5411",
) -> dict[str, Any]:
    """
    Versioned NPCI UPI MDR policy engine reflecting live Dec 17, 2026 reality:
      - CURRENT_ZERO_MDR: Oct 15, 2026 rollout deferred Oct 13, 2026 past Diwali; no revised date notified yet.
      - PROPOSED_SEP2026_0_4_PCT: Models 0.4% above Rs.2,000 capped at Rs.300 (at Rs.75,000+),
        Rs.0 for <=Rs.2,000 & P2PM small merchants, and Rs.5 flat concessional for fuel/utilities.
    """
    mode = policy_mode.strip().upper()
    amt = max(0.0, float(ticket_inr))
    if mode == "CURRENT_ZERO_MDR":
        mdr_inr = 0.0
        rule = "ZERO_MDR_ACTIVE_POST_DEFERRAL"
        effective_note = "NPCI deferred the Oct 15, 2026 MDR rollout on Oct 13, 2026; awaiting fresh notification as of Dec 2026."
    else:
        if is_p2pm_exempt or amt <= 2000.0:
            mdr_inr = 0.0
            rule = "EXEMPT_P2PM_OR_SUB_2000"
        elif mcc in ALLOWED_CONCESSIONAL_FLAT5_MCCS:
            mdr_inr = 5.0
            rule = "CONCESSIONAL_FLAT_5_INR"
        else:
            mdr_inr = round(min(300.0, amt * 0.004), 2)
            rule = "GENERAL_P2M_0_4_PCT_CAP_300"
        effective_note = "Proposed Sept 2026 framework scenario (upside ready; customer is never charged MDR)."

    return {
        "policy_mode": mode,
        "ticket_inr": round(amt, 2),
        "is_p2pm_exempt": bool(is_p2pm_exempt),
        "mcc": mcc,
        "mdr_inr": mdr_inr,
        "rule_applied": rule,
        "customer_surcharge_allowed": False,
        "effective_note": effective_note,
        "evaluated_utc": datetime.now(timezone.utc).isoformat(),
    }


def build_munim_behavioral_nudge(
    *,
    shop_name: str,
    bank_balance_inr: float,
    upcoming_7d_obligations_inr: float,
    overdue_buyer_recoverable_inr: float,
    safe_to_spend_p10_inr: float,
    alerts_sent_today: int = 0,
    daily_alert_budget: int = 2,
) -> dict[str, Any]:
    """
    Human-Mind Behavioral Munim Layer:
      1. Cash-Balance Illusion Breaker (visible balance vs true P10 Safe-to-Spend after obligations)
      2. Zero-Debt-First Priority (RECOVER_OWN_CASH -> HOLD_AND_SPEND -> EVALUATE_DISCOUNT_CREDIT)
      3. Alert-Fatigue Budget (caps non-critical pushes at <=2/day so merchants trust Soundbox briefs)
    """
    illusion_gap = round(max(0.0, bank_balance_inr - safe_to_spend_p10_inr), 2)
    clean_shop = shop_name.split("(")[0].strip()

    if overdue_buyer_recoverable_inr >= 10000.0 and safe_to_spend_p10_inr < upcoming_7d_obligations_inr * 0.25:
        action = "RECOVER_OWN_CASH_FIRST"
        hinglish = (
            f"{clean_shop}: Bank mein Rs.{bank_balance_inr:,.0f} dikh raha hai, par bill ke baad asli "
            f"Safe-to-Spend Rs.{safe_to_spend_p10_inr:,.0f} hai. Loan lene se pehle Rs.{overdue_buyer_recoverable_inr:,.0f} "
            f"pending buyer payment 0% interest par wapas mangwayein."
        )
        priority = "HIGH"
    elif safe_to_spend_p10_inr <= 5000.0 and upcoming_7d_obligations_inr > bank_balance_inr:
        action = "EVALUATE_CLOSED_END_DISCOUNT_CREDIT"
        hinglish = (
            f"{clean_shop}: Is hafte Rs.{upcoming_7d_obligations_inr:,.0f} bill due hai. "
            f"Sirf tabhi closed-end supplier drawdown lein jab cash discount credit cost se zyada ho."
        )
        priority = "HIGH"
    else:
        action = "NO_DEBT_NEEDED_HOLD_STEADY"
        hinglish = (
            f"{clean_shop}: Galla surakshit hai. Asli Safe-to-Spend Rs.{safe_to_spend_p10_inr:,.0f} hai. "
            f"Aaj koi loan lene ki zaroorat nahi."
        )
        priority = "LOW"

    suppress_for_fatigue = (priority == "LOW" and alerts_sent_today >= daily_alert_budget)
    return {
        "recommended_action": action,
        "priority": priority,
        "cash_illusion_gap_inr": illusion_gap,
        "illusion_warning": illusion_gap >= 25000.0,
        "suppress_push_alert_fatigue": suppress_for_fatigue,
        "alerts_sent_today": alerts_sent_today,
        "daily_alert_budget": daily_alert_budget,
        "hinglish_munim_note": hinglish,
        "design_principle": "Anti-debt trust first: never push credit when cash recovery or holding steady solves the week.",
    }
