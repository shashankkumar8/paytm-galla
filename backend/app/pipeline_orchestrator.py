"""
Paytm Galla Autopilot v8.0 - Unified 8-Stage Treasury Pipeline Orchestrator
& Bottom-Up Paytm Adaptation Impact Simulator.

Turns separate ML, forensics, regulatory and settlement components into ONE deterministic,
observable, merchant-readable decision packet with per-stage timing and zero LLM calls
on financial state, identity checksums, or APR arithmetic.
"""
from __future__ import annotations

import time
from typing import Any

from .invoice_parser import InvoiceDeduplicator, parse_gst_invoice_pdf, parse_whatsapp_hinglish_bill
from .kfs_and_governance import FrozenDLGPortfolioTracker, GallaAuditMerkleLedger
from .paytm_core_guards import (
    build_munim_behavioral_nudge,
    evaluate_four_truth_domains,
    evaluate_versioned_upi_mdr,
)
from .split_settlement_engine import build_collect_before_credit_action
from .treasury_autopilot import (
    ScopedTreasuryAutopilot,
    analyze_counterparty_cadence,
    default_counterparty_streams,
)
from .underwriting_optimizer import CashFlowUnderwriter


def build_soundbox_dual_display_payload(
    *,
    shop_name: str,
    safe_to_spend_inr: float,
    opening_cash_inr: float,
    overdue_buyer: str,
    overdue_amount_inr: float,
    gap_after_recovery_inr: float,
    net_discount_profit_inr: float,
    recommended_action: str,
    language: str = "hinglish",
    four_truth_summary: dict[str, Any] | None = None,
    alerts_sent_today: int = 0,
    daily_alert_budget: int = 2,
) -> dict[str, Any]:
    """
    Model a dual-display payload aligned with Paytm's AI Soundbox form factor
    (top status strip + interactive front screen + concise voice-ready text; opt-in only).
    """
    clean_shop = shop_name.split("(")[0].strip()
    is_hi = language.lower().startswith("h")

    if recommended_action == "RECOVER_OWN_CASH_FIRST":
        top_banner = f"ASLI SAFE: Rs.{safe_to_spend_inr:,.0f}" if is_hi else f"SAFE TO SPEND: Rs.{safe_to_spend_inr:,.0f}"
        cta_label = "UPI Reminder Preview" if not is_hi else "Reminder Bhejein (0%)"
        voice_text = (
            f"Namaste {clean_shop}. Bank mein Rs.{opening_cash_inr:,.0f} hain, par upcoming bill ke baad "
            f"asli Safe-to-Spend Rs.{safe_to_spend_inr:,.0f} hai. Loan se pehle {overdue_buyer} ka "
            f"Rs.{overdue_amount_inr:,.0f} zero-interest wapas mangwayein."
            if is_hi
            else f"{clean_shop}: Your settled balance is Rs.{opening_cash_inr:,.0f}, while true Safe-to-Spend is "
                 f"Rs.{safe_to_spend_inr:,.0f}. Recover Rs.{overdue_amount_inr:,.0f} from {overdue_buyer} before borrowing."
        )
        accent = "AMBER"
    elif recommended_action == "EVALUATE_CLOSED_END_DISCOUNT_CREDIT" and net_discount_profit_inr > 0:
        top_banner = f"BILL GAP: Rs.{gap_after_recovery_inr:,.0f}"
        cta_label = "Compare Closed-End Offers" if not is_hi else "Discount Profit Dekhein"
        voice_text = (
            f"{clean_shop}, recovery ke baad bhi Rs.{gap_after_recovery_inr:,.0f} ki kami hai. "
            f"Closed-end supplier payment se Rs.{net_discount_profit_inr:,.0f} net discount bach sakta hai."
            if is_hi
            else f"Residual gap after recovery is Rs.{gap_after_recovery_inr:,.0f}. Closed-end invoice financing "
                 f"models Rs.{net_discount_profit_inr:,.0f} net early-payment savings."
        )
        accent = "BLUE"
    else:
        top_banner = f"GALLA SAFE: Rs.{safe_to_spend_inr:,.0f}"
        cta_label = "No Action Needed" if not is_hi else "Sab Theek Hai"
        voice_text = (
            f"{clean_shop}, aapka galla surakshit hai. Aaj Rs.{safe_to_spend_inr:,.0f} tak bina risk kharch kar sakte hain."
            if is_hi
            else f"{clean_shop}, cash buffer is healthy. You can safely commit up to Rs.{safe_to_spend_inr:,.0f} today."
        )
        accent = "GREEN"

    return {
        "device_profile": "PAYTM_AI_SOUNDBOX_DUAL_DISPLAY_PREVIEW",
        "language": "hinglish" if is_hi else "english",
        "top_strip_status": top_banner,
        "accent_tone": accent,
        "front_screen": {
            "merchant_label": clean_shop,
            "bank_balance_visible_inr": round(opening_cash_inr, 2),
            "true_safe_to_spend_p10_inr": round(safe_to_spend_inr, 2),
            "cash_illusion_gap_inr": round(max(0.0, opening_cash_inr - safe_to_spend_inr), 2),
            "primary_cta": cta_label,
        },
        "voice_script_opt_in_only": voice_text,
        "auto_tts_disabled": True,
        "nudge_budget": {
            "alerts_sent_today": int(alerts_sent_today),
            "daily_low_priority_cap": int(daily_alert_budget),
            "remaining_today": max(0, int(daily_alert_budget) - int(alerts_sent_today)),
            "low_priority_suppressed": recommended_action == "NO_DEBT_NEEDED_HOLD_STEADY" and int(alerts_sent_today) >= int(daily_alert_budget),
        },
        "truth_separation_panel": {
            "payment_truth": f"Rs.{float((four_truth_summary or {}).get('payment_truth_success_inr', 18500.0)):,.0f} confirmed paid",
            "soundbox_alert_truth": (
                f"{int((four_truth_summary or {}).get('device_soundbox_silent_on_success', 1))} silent audio alert (do not re-collect)"
                if int((four_truth_summary or {}).get('device_soundbox_silent_on_success', 1)) > 0
                else "All Soundbox audio alerts delivered"
            ),
            "bank_settlement_truth": (
                f"Rs.{float((four_truth_summary or {}).get('settlement_confirmed_utr_inr', 12000.0)):,.0f} UTR settled | "
                f"Rs.{float((four_truth_summary or {}).get('settlement_batch_pending_inr', 6500.0)):,.0f} pending batch"
            ),
        },
    }


def run_treasury_pipeline(
    *,
    merchant_profile: dict[str, Any],
    history_df: Any,
    forecaster: Any,
    underwriter: CashFlowUnderwriter,
    autopilot: ScopedTreasuryAutopilot,
    ledger: GallaAuditMerkleLedger,
    dlg_tracker: FrozenDLGPortfolioTracker,
    kfs_pdf_cache: dict[str, bytes],
    portfolio_el_pct: float,
    opening_cash_inr: float | None = None,
    invoice_pdf_bytes: bytes | None = None,
    whatsapp_message_text: str | None = None,
    facility_type: str = "CLOSED_END_INVOICE_DRAWDOWN",
    requested_dlg_cover_pct: float = 4.5,
    mdr_policy_mode: str = "CURRENT_ZERO_MDR",
    language: str = "hinglish",
    alerts_sent_today: int = 0,
    supplier_history: dict[str, Any] | None = None,
    demand_shock_pct: float = 0.0,
    buyer_extra_delay_days: int = 0,
    encumbered_cash_inr: float = 0.0,
) -> dict[str, Any]:
    """Execute the full 8-stage evidence-first merchant treasury pipeline end-to-end."""
    t_all = time.perf_counter()
    stages: list[dict[str, Any]] = []
    mid = str(merchant_profile["merchant_id"])
    shop_name = str(merchant_profile.get("shop_name", mid))
    gross_opening_cash = float(opening_cash_inr if opening_cash_inr is not None else merchant_profile.get("opening_cash", 55000.0))
    encumbered = round(max(0.0, float(encumbered_cash_inr)), 2)
    base_cash = round(max(0.0, gross_opening_cash - encumbered), 2)

    # Stage 1: Four-Truth-Domain Reconciliation (Payment / Soundbox / UTR / Spendable)
    t0 = time.perf_counter()
    sample_events = [
        {"txn_ref": f"{mid}-T1", "amount_inr": 12000.0, "payment_status": "SUCCESS", "soundbox_ack_received": False, "settlement_status": "SETTLED_UTR", "utr": "UTR6351901122"},
        {"txn_ref": f"{mid}-T2", "amount_inr": 6500.0, "payment_status": "SUCCESS", "soundbox_ack_received": True, "settlement_status": "BATCH_PENDING", "utr": ""},
    ]
    four_truth = evaluate_four_truth_domains(sample_events, settled_opening_bank_cash_inr=base_cash)
    stages.append({
        "stage": 1, "id": "FOUR_TRUTH_RECONCILIATION", "status": "PASS",
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "summary": f"Spendable UTR cash Rs.{four_truth['spendable_treasury_cash_inr']:,.0f} (excluded Rs.{four_truth['unsettled_excluded_from_credit_basis_inr']:,.0f} unsettled; silent Soundbox != failed).",
    })

    # Stage 2: Counterparty Recurrence (Sector-Specific)
    t0 = time.perf_counter()
    cadence = analyze_counterparty_cadence(default_counterparty_streams(mid), current_day_index=180 + max(0, int(buyer_extra_delay_days)))
    overdue = next((s for s in cadence["streams"] if s["status"] == "MISSING_EXPECTED_INFLOW"), None)
    stages.append({
        "stage": 2, "id": "COUNTERPARTY_CADENCE", "status": "ALERT" if overdue else "PASS",
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "summary": (
            f"{overdue['counterparty']} overdue {overdue['days_overdue']}d (Rs.{overdue['avg_amount_inr']:,.0f}, P={overdue['p_absent_or_churn']})."
            if overdue else "All recurring buyer inflows on schedule."
        ),
    })

    # Stage 3: Deterministic Invoice Forensics (PDF or Hinglish WhatsApp)
    t0 = time.perf_counter()
    local_dedup = InvoiceDeduplicator()
    invoice: dict[str, Any] | None = None
    if invoice_pdf_bytes:
        invoice = parse_gst_invoice_pdf(invoice_pdf_bytes, deduplicator=local_dedup)
    elif whatsapp_message_text:
        invoice = parse_whatsapp_hinglish_bill(whatsapp_message_text, deduplicator=local_dedup)
    stages.append({
        "stage": 3, "id": "INVOICE_FORENSICS",
        "status": "PASS" if (invoice and invoice["gstin_validation"]["fully_valid"]) else ("BLOCKED" if invoice else "SKIPPED"),
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "summary": (
            f"{invoice['invoice_no']} Rs.{invoice['amount_inr']:,.0f} | Mod-36 OK={invoice['gstin_validation']['fully_valid']} | Disc Rs.{invoice['early_payment_savings_inr']:,.2f}."
            if invoice else "No invoice artifact provided; baseline forecast only."
        ),
    })

    # Stage 4: 14-Day Temporal Conformal Cash-Cliff Forecast
    t0 = time.perf_counter()
    scheduled = [invoice] if invoice else []
    cliff = forecaster.forecast_14_days_and_cliff(history_df, opening_cash_inr=base_cash, scheduled_invoices=scheduled, demand_shock_pct=demand_shock_pct)
    gap_before = float(cliff["working_capital_gap_inr"])
    stages.append({
        "stage": 4, "id": "TCP_14D_CASH_CLIFF", "status": "ALERT" if cliff["cliff_detected"] else "PASS",
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "summary": f"Safe-to-Spend Rs.{cliff['safe_to_spend_today_inr']:,.0f} | Modeled cliff gap Rs.{gap_before:,.0f} ({cliff['cliff_date'] or 'none'}).",
    })

    # Stage 5: Collect-Before-Credit Netting (Zero-Interest Recovery First!)
    t0 = time.perf_counter()
    if overdue:
        collect_plan = build_collect_before_credit_action(
            merchant_vpa=f"{mid.lower()}.store@pthdfc",
            merchant_name=shop_name,
            overdue_counterparty=str(overdue["counterparty"]),
            overdue_amount_inr=float(overdue["avg_amount_inr"]),
            days_overdue=int(overdue["days_overdue"]),
            working_capital_gap_inr=gap_before,
        )
        gap_after = float(collect_plan["gap_after_recovery_inr"])
        overdue_amt = float(overdue["avg_amount_inr"])
    else:
        collect_plan = {"overdue_found": False, "gap_before_recovery_inr": gap_before, "gap_after_recovery_inr": gap_before, "estimated_borrowing_cost_saved_inr": 0.0, "loan_completely_avoided": False}
        gap_after = gap_before
        overdue_amt = 0.0
    stages.append({
        "stage": 5, "id": "COLLECT_BEFORE_CREDIT_NETTING", "status": "PASS",
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "summary": f"Gap Rs.{gap_before:,.0f} -> Rs.{gap_after:,.0f} after recoverable Rs.{overdue_amt:,.0f} (0% interest first).",
    })

    # Stage 6: Versioned MDR Policy Check (Current Deferred Default)
    t0 = time.perf_counter()
    mdr_eval = evaluate_versioned_upi_mdr(ticket_inr=5000.0, policy_mode=mdr_policy_mode, mcc="5411")
    stages.append({
        "stage": 6, "id": "VERSIONED_MDR_POLICY", "status": "PASS",
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "summary": f"{mdr_eval['policy_mode']}: Rs.{mdr_eval['mdr_inr']:.2f} on Rs.5,000 P2M ticket (no customer surcharge).",
    })

    # Stage 7: 8-Gate Mandate, Anti-Collusion & RBI Para 20(i) Closed-End DLG Evaluation
    t0 = time.perf_counter()
    decision: dict[str, Any] | None = None
    net_profit = 0.0
    if invoice is not None:
        residual_gap = gap_after if gap_after > 0 else gap_before
        decision = autopilot.evaluate_sandbox_decision(
            merchant_profile=merchant_profile,
            invoice=invoice,
            cliff_gap_inr=max(15000.0, residual_gap) if residual_gap > 0 else 0.0,
            underwriter=underwriter,
            portfolio_el_pct=portfolio_el_pct,
            ledger=ledger,
            dlg_tracker=dlg_tracker,
            kfs_pdf_cache=kfs_pdf_cache,
            facility_type=facility_type,
            requested_dlg_cover_pct=requested_dlg_cover_pct,
            supplier_history=supplier_history,
        )
        net_profit = float((decision.get("disbursal") or {}).get("net_merchant_profit_inr", 0.0))
        d_status = "PASS" if decision.get("sandbox_decision_passed") else "BLOCKED"
        d_summary = f"{decision['decision']}: {decision['reason']}"
    else:
        d_status = "SKIPPED"
        d_summary = "No invoice submitted; credit gates not triggered."
    stages.append({
        "stage": 7, "id": "EIGHT_GATE_DECISION_ENGINE", "status": d_status,
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "summary": d_summary,
    })

    # Stage 8: Behavioral Munim & Paytm AI Soundbox Dual-Display Brief
    t0 = time.perf_counter()
    munim = build_munim_behavioral_nudge(
        shop_name=shop_name,
        bank_balance_inr=base_cash,
        upcoming_7d_obligations_inr=float(cadence["predicted_7d_recurring_obligations_inr"]),
        overdue_buyer_recoverable_inr=overdue_amt,
        safe_to_spend_p10_inr=float(cliff["safe_to_spend_today_inr"]),
        alerts_sent_today=alerts_sent_today,
    )
    soundbox = build_soundbox_dual_display_payload(
        shop_name=shop_name,
        safe_to_spend_inr=float(cliff["safe_to_spend_today_inr"]),
        opening_cash_inr=base_cash,
        overdue_buyer=str(overdue["counterparty"]) if overdue else "Buyer",
        overdue_amount_inr=overdue_amt,
        gap_after_recovery_inr=gap_after,
        net_discount_profit_inr=net_profit,
        recommended_action=str(munim["recommended_action"]),
        language=language,
        four_truth_summary=four_truth["truth_domains"],
        alerts_sent_today=alerts_sent_today,
        daily_alert_budget=2,
    )
    stages.append({
        "stage": 8, "id": "SOUNDBOX_MUNIM_BRIEF", "status": "PASS",
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "summary": f"Action: {munim['recommended_action']} | Illusion gap Rs.{munim['cash_illusion_gap_inr']:,.0f}.",
    })

    total_ms = round((time.perf_counter() - t_all) * 1000.0, 2)
    return {
        "pipeline_version": "9.0.0",
        "merchant_id": mid,
        "shop_name": shop_name,
        "execution_environment": "SANDBOX_ONLY",
        "real_funds_moved": False,
        "llm_calls_used": 0,
        "total_pipeline_ms": total_ms,
        "stages": stages,
        "liquidity_waterfall": {
            "visible_bank_cash_inr": round(gross_opening_cash, 2),
            "encumbered_hold_or_lien_inr": encumbered,
            "unencumbered_opening_cash_inr": round(base_cash, 2),
            "settled_utr_treasury_cash_inr": four_truth["spendable_treasury_cash_inr"],
            "unsettled_excluded_inr": four_truth["unsettled_excluded_from_credit_basis_inr"],
            "invoice_payable_inr": float(invoice["amount_inr"]) if invoice else 0.0,
            "gap_before_recovery_inr": round(gap_before, 2),
            "recoverable_buyer_cash_inr": round(overdue_amt, 2),
            "residual_gap_after_recovery_inr": round(gap_after, 2),
            "borrowing_avoided_inr": round(max(0.0, gap_before - gap_after), 2),
            "potential_discount_savings_inr": float(invoice["early_payment_savings_inr"]) if invoice else 0.0,
            "modeled_net_profit_inr": round(net_profit, 2),
        },
        "four_truth": four_truth,
        "cadence": cadence,
        "collect_before_credit": collect_plan,
        "invoice": invoice,
        "cashflow_cliff": cliff,
        "mdr_policy": mdr_eval,
        "decision": decision,
        "munim": munim,
        "soundbox_dual_display": soundbox,
    }


def simulate_paytm_adaptation_pnl(
    *,
    addressable_stores: int = 1000000,
    adoption_pct: float = 10.0,
    avg_monthly_invoice_draw_inr: float = 85000.0,
    partner_dist_take_rate_pct: float = 2.0,
    dlg_loss_reduction_bps: int = 60,
) -> dict[str, Any]:
    """
    Transparent, assumption-labelled bottom-up Paytm pilot/scale scenario model.
    Uses caller-supplied assumptions (NOT claimed as Paytm official forecasts or internal metrics).
    """
    active_stores = int(round(max(0, addressable_stores) * (max(0.0, adoption_pct) / 100.0)))
    annual_throughput_cr = round((active_stores * max(0.0, avg_monthly_invoice_draw_inr) * 12.0) / 1e7, 2)
    annual_dist_rev_cr = round(annual_throughput_cr * (max(0.0, partner_dist_take_rate_pct) / 100.0), 2)
    dlg_savings_cr = round(annual_throughput_cr * (max(0, dlg_loss_reduction_bps) / 10000.0), 2)
    return {
        "model_type": "ILLUSTRATIVE_ASSUMPTION_CALCULATOR",
        "not_official_paytm_guidance": True,
        "assumptions": {
            "addressable_stores": addressable_stores,
            "adoption_pct": round(adoption_pct, 2),
            "avg_monthly_invoice_draw_inr": round(avg_monthly_invoice_draw_inr, 2),
            "partner_dist_take_rate_pct": round(partner_dist_take_rate_pct, 2),
            "dlg_loss_reduction_bps": int(dlg_loss_reduction_bps),
        },
        "outputs": {
            "active_merchants": active_stores,
            "annual_closed_end_invoice_throughput_cr": annual_throughput_cr,
            "illustrative_annual_fs_distribution_revenue_cr": annual_dist_rev_cr,
            "illustrative_annual_dlg_loss_savings_cr": dlg_savings_cr,
            "combined_illustrative_annual_impact_cr": round(annual_dist_rev_cr + dlg_savings_cr, 2),
        },
        "pilot_basis": "Day-45 Pilot Gate: >=18% recovery/discount conversion AND 7+ DPD EPD <2.0% (rollback >2.5%); Day-120 Vintage Scale Gate: 90+ DPD EL <3.5% (rollback >4.2% under RBI 5% DLG cap).",
    }
