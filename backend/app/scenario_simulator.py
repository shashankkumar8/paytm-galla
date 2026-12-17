"""
Paytm Galla Autopilot v9.0.0 - Deterministic Demo Scenario Simulator,
Relationship-Safe Collection Reminders, Zero-Debt Win Receipts & Readiness Exporter.

All outputs are deterministic, auditable, and explicitly labeled as synthetic/sandbox
simulation data when operating outside a live partner integration.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .pipeline_orchestrator import run_treasury_pipeline
from .underwriting_optimizer import simulate_flex_edi_slow_day_shield

SCENARIO_PRESETS: dict[str, dict[str, Any]] = {
    "NORMAL_CYCLE": {
        "id": "NORMAL_CYCLE",
        "label": "Normal Cycle",
        "short_tag": "Baseline",
        "description": "Regular storefront inflows, 1 overdue B2B buyer, verified repeat GST supplier with 2% early discount.",
        "demand_shock_pct": 0.0,
        "buyer_extra_delay_days": 0,
        "facility_type": "CLOSED_END_INVOICE_DRAWDOWN",
        "requested_dlg_cover_pct": 4.5,
        "simulate_collusion_shell": False,
        "daily_collection_override_inr": 24000.0,
    },
    "FESTIVAL_SURGE_40": {
        "id": "FESTIVAL_SURGE_40",
        "label": "Festival Surge +40%",
        "short_tag": "+40% Sales",
        "description": "Diwali/festive inflow surge (+40%) raises P10 Safe-to-Spend and shrinks or eliminates borrowing need.",
        "demand_shock_pct": 40.0,
        "buyer_extra_delay_days": 0,
        "facility_type": "CLOSED_END_INVOICE_DRAWDOWN",
        "requested_dlg_cover_pct": 4.5,
        "simulate_collusion_shell": False,
        "daily_collection_override_inr": 36000.0,
    },
    "MONSOON_BANDH_SLUMP_35": {
        "id": "MONSOON_BANDH_SLUMP_35",
        "label": "Monsoon / Bandh -35%",
        "short_tag": "-35% Slump",
        "description": "Severe weather or bandh drop (-35%) widens cash cliff and triggers Slow-Day Shield (Rs.0 sweep, Rs.0 penalty).",
        "demand_shock_pct": -35.0,
        "buyer_extra_delay_days": 0,
        "facility_type": "CLOSED_END_INVOICE_DRAWDOWN",
        "requested_dlg_cover_pct": 4.5,
        "simulate_collusion_shell": False,
        "daily_collection_override_inr": 3200.0,
    },
    "B2B_BUYER_7DAY_DELAY": {
        "id": "B2B_BUYER_7DAY_DELAY",
        "label": "Buyer 7-Day Delay",
        "short_tag": "+7d Late",
        "description": "Regular B2B buyer slips an extra 7 days; escalates relationship-safe reminder and highlights 0% recovery savings.",
        "demand_shock_pct": 0.0,
        "buyer_extra_delay_days": 7,
        "facility_type": "CLOSED_END_INVOICE_DRAWDOWN",
        "requested_dlg_cover_pct": 4.5,
        "simulate_collusion_shell": False,
        "daily_collection_override_inr": 21000.0,
    },
    "FAKE_COUSIN_GSTIN_COLLUSION": {
        "id": "FAKE_COUSIN_GSTIN_COLLUSION",
        "label": "Fake Cousin GSTIN",
        "short_tag": "Collusion Test",
        "description": "Valid Mod-36 GSTIN with 0 prior payout history and inflated bill triggers G7 Anti-Collusion KYB hold.",
        "demand_shock_pct": 0.0,
        "buyer_extra_delay_days": 0,
        "facility_type": "CLOSED_END_INVOICE_DRAWDOWN",
        "requested_dlg_cover_pct": 4.5,
        "simulate_collusion_shell": True,
        "daily_collection_override_inr": 24000.0,
    },
    "REVOLVING_DLG_TOGGLE": {
        "id": "REVOLVING_DLG_TOGGLE",
        "label": "Revolving DLG Toggle",
        "short_tag": "RBI Block",
        "description": "Attempts 5% DLG on a revolving credit line; G8 hard-blocks under RBI Digital Lending Directions 2025.",
        "demand_shock_pct": 0.0,
        "buyer_extra_delay_days": 0,
        "facility_type": "REVOLVING_CREDIT_LINE",
        "requested_dlg_cover_pct": 5.0,
        "simulate_collusion_shell": False,
        "daily_collection_override_inr": 24000.0,
    },
}


def list_scenario_presets() -> list[dict[str, Any]]:
    return [
        {
            "id": p["id"],
            "label": p["label"],
            "short_tag": p["short_tag"],
            "description": p["description"],
            "demand_shock_pct": p["demand_shock_pct"],
            "facility_type": p["facility_type"],
        }
        for p in SCENARIO_PRESETS.values()
    ]


def build_relationship_safe_reminder(
    *,
    merchant_name: str,
    buyer_name: str,
    amount_inr: float,
    days_overdue: int,
    cadence_days_mean: float,
    upi_uri_preview: str,
    language: str = "hinglish",
) -> dict[str, Any]:
    """
    Craft a merchant-approved, relationship-safe buyer collection reminder that respects
    historical buyer payment cadence (never sends coercive or premature reminders).
    """
    clean_shop = merchant_name.split("(")[0].strip()
    is_hi = language.lower().startswith("h")

    if days_overdue <= 2:
        tone = "WITHIN_GRACE_WINDOW"
        tone_label = "Wait (Respects Grace Window)"
        send_recommended = False
        respect_note = (
            f"Buyer normally pays every {cadence_days_mean:.0f} days. Holding nudge inside 2-day grace buffer "
            "to preserve long-term B2B relationship."
        )
        draft_hi = f"Namaste {buyer_name} ji, sirf regular billing check-in hai. Koi jaldi nahi - {clean_shop}."
        draft_en = f"Hello {buyer_name}, routine account check-in from {clean_shop}. No rush while within your usual cycle."
    elif days_overdue <= 6:
        tone = "GENTLE_CHECKIN"
        tone_label = "Gentle Check-in (Relationship-Safe)"
        send_recommended = True
        respect_note = (
            f"Buyer pays every ~{cadence_days_mean:.0f} days and is now {days_overdue} days past schedule. "
            "Polite one-tap reminder avoids awkward follow-up calls."
        )
        draft_hi = (
            f"Namaste {buyer_name} ji, umeed hai sab badiya hoga. Aapka regular Rs.{amount_inr:,.0f} bill "
            f"{days_overdue} din se pending dikh raha hai. Suvidha anusar is link se clear kar dein: {upi_uri_preview} - Dhanyavaad, {clean_shop}."
        )
        draft_en = (
            f"Hello {buyer_name}, hope business is going well. Sharing a polite reminder for your regular "
            f"Rs.{amount_inr:,.0f} invoice ({days_overdue} days past your usual {cadence_days_mean:.0f}-day cycle). "
            f"Payment preview: {upi_uri_preview} - Warm regards, {clean_shop}."
        )
    else:
        tone = "POLITE_PRIORITY_FOLLOWUP"
        tone_label = "Polite Priority Follow-up (Supplier Bill Due)"
        send_recommended = True
        respect_note = (
            f"{days_overdue} days overdue past the {cadence_days_mean:.0f}-day cadence; recovering this receivable "
            "directly prevents unnecessary supplier borrowing."
        )
        draft_hi = (
            f"Namaste {buyer_name} ji, hamare wholesale supplier ki payment is hafte due hai. "
            f"Aapka Rs.{amount_inr:,.0f} ({days_overdue} din se pending) aaj settle ho jaye toh badi madad hogi: "
            f"{upi_uri_preview} - Bahut dhanyavaad, {clean_shop}."
        )
        draft_en = (
            f"Hello {buyer_name}, we have a distributor invoice due this week and would really appreciate "
            f"settling your regular Rs.{amount_inr:,.0f} balance ({days_overdue} days overdue) at your earliest convenience: "
            f"{upi_uri_preview} - Thank you, {clean_shop}."
        )

    return {
        "buyer_name": buyer_name,
        "amount_inr": round(float(amount_inr), 2),
        "days_overdue": int(days_overdue),
        "cadence_days_mean": round(float(cadence_days_mean), 1),
        "tone": tone,
        "tone_label": tone_label,
        "send_recommended": send_recommended,
        "cadence_respect_note": respect_note,
        "draft_message": draft_hi if is_hi else draft_en,
        "draft_hinglish": draft_hi,
        "draft_english": draft_en,
        "upi_uri_preview": upi_uri_preview,
        "requires_merchant_approval": True,
        "real_message_sent": False,
        "status": "DRAFT_PREVIEW_NOT_SENT",
    }


def build_zero_debt_win_receipt(
    *,
    scenario_id: str,
    pipeline_out: dict[str, Any],
    language: str = "hinglish",
) -> dict[str, Any]:
    """
    Generate a clear 'Zero-Debt Win' receipt whenever Galla avoids unnecessary debt,
    shrinks borrowing via 0% buyer recovery, or blocks a non-compliant / collusive loan.
    """
    wf = pipeline_out.get("liquidity_waterfall") or {}
    dec = pipeline_out.get("decision") or {}
    decision_code = str(dec.get("decision") or "")
    gap_before = float(wf.get("gap_before_recovery_inr", 0.0))
    gap_after = float(wf.get("residual_gap_after_recovery_inr", 0.0))
    borrowing_avoided = float(wf.get("borrowing_avoided_inr", 0.0))
    invoice_amt = float(wf.get("invoice_payable_inr", 0.0))
    net_profit = float(wf.get("modeled_net_profit_inr", 0.0))
    is_hi = language.lower().startswith("h")

    # Estimate 14-day financing cost avoided (~0.89% all-in over 14 days at ~14.5% APR + 0.35% fee)
    est_cost_saved = round(borrowing_avoided * (0.145 * 14.0 / 365.0 + 0.0035), 2)

    if decision_code == "ABORTED_REVOLVING_DLG_PROHIBITED":
        win_type = "NON_COMPLIANT_DLG_BLOCKED"
        badge = "RBI DLD 2025 PROTECTION"
        headline = "Non-Compliant Revolving DLG Blocked"
        protected_inr = round(max(gap_before, 50000.0), 2)
        takeaway_hi = (
            "Galla ne revolving credit par DLG ko rok diya (RBI Digital Lending Directions 2025). "
            "Merchant aur Paytm dono compliance risk se surakshit rahe."
        )
        takeaway_en = (
            "Galla blocked a prohibited 5% DLG on a revolving credit line under RBI Digital Lending Directions 2025, "
            "preventing a regulatory breach before any sanction."
        )
        achieved = True
    elif decision_code in ("ABORTED_ANTI_COLLUSION_REVIEW", "ABORTED_DUPLICATE_FINANCING", "ABORTED_INVALID_MOD36_GSTIN"):
        win_type = "FRAUD_OR_COLLUSION_BLOCKED"
        badge = "ANTI-COLLUSION & FRAUD WIN"
        headline = "Risky / Shell-Supplier Drawdown Blocked"
        protected_inr = round(max(invoice_amt, gap_before), 2)
        takeaway_hi = (
            f"Naye/unverified supplier par Rs.{protected_inr:,.0f} ka payout auto-block hua. "
            "Fake cousin GSTIN ya double-financing se zero loss."
        )
        takeaway_en = (
            f"Blocked Rs.{protected_inr:,.0f} autopay to an unverified shell/collusive GSTIN with 0 prior history. "
            "Held safely for human KYB verification."
        )
        achieved = True
    elif decision_code == "ABORTED_NEGATIVE_OR_LOW_ARBITRAGE":
        win_type = "LOW_VALUE_LOAN_BLOCKED"
        badge = "NEGATIVE-PROFIT LOAN BLOCKED"
        headline = "Unprofitable Loan Avoided"
        protected_inr = round(max(gap_before, 15000.0), 2)
        takeaway_hi = "Supplier cash discount credit cost se kam tha, isliye Galla ne ghaate ka loan rok diya."
        takeaway_en = "Supplier discount did not beat financing cost, so Galla declined to recommend an unprofitable drawdown."
        achieved = True
    elif gap_after == 0.0 and (gap_before == 0.0 or borrowing_avoided > 0.0):
        win_type = "ZERO_DEBT_FULL_COVERAGE"
        badge = "100% ZERO-DEBT WIN"
        headline = "Zero Borrowing Needed This Cycle"
        protected_inr = round(max(borrowing_avoided, invoice_amt), 2)
        takeaway_hi = (
            f"Strong collections aur 0% buyer recovery se Rs.{protected_inr:,.0f} ka bill bina kisi loan ke cover ho raha hai!"
        )
        takeaway_en = (
            f"Healthy inflows plus 0%-interest buyer recovery cover the full cycle with zero new borrowing required."
        )
        achieved = True
    elif borrowing_avoided > 0.0:
        win_type = "DEBT_SHRUNK_BY_RECOVERY"
        badge = "DEBT CUT VIA 0% RECOVERY"
        headline = f"Borrowing Cut by Rs.{borrowing_avoided:,.0f} at 0% Interest"
        protected_inr = borrowing_avoided
        takeaway_hi = (
            f"Loan lene se pehle Rs.{borrowing_avoided:,.0f} overdue buyer cash recover karne par "
            f"sirf Rs.{gap_after:,.0f} ka gap bachta hai aur Rs.{est_cost_saved:,.0f} interest bachta hai."
        )
        takeaway_en = (
            f"Recovering Rs.{borrowing_avoided:,.0f} in overdue buyer cash first cuts the credit need to "
            f"Rs.{gap_after:,.0f}, saving ~Rs.{est_cost_saved:,.0f} in 14-day financing cost (modeled net discount profit: Rs.{net_profit:,.0f})."
        )
        achieved = True
    else:
        win_type = "CREDIT_DISCOUNT_ARBITRAGE"
        badge = "NET-POSITIVE DISCOUNT CREDIT"
        headline = f"Closed-End Credit Earns +Rs.{net_profit:,.0f} Net Discount"
        protected_inr = round(max(0.0, net_profit), 2)
        takeaway_hi = f"Closed-end supplier drawdown par discount credit cost se Rs.{net_profit:,.0f} zyada hai."
        takeaway_en = f"Closed-end invoice drawdown captures +Rs.{net_profit:,.0f} net discount above financing cost."
        achieved = False

    return {
        "achieved": achieved,
        "win_type": win_type,
        "badge": badge,
        "headline": headline,
        "scenario_id": scenario_id,
        "debt_avoided_or_blocked_inr": round(protected_inr, 2),
        "estimated_interest_saved_inr": est_cost_saved,
        "residual_gap_inr": round(gap_after, 2),
        "modeled_net_discount_profit_inr": round(net_profit, 2),
        "merchant_takeaway": takeaway_hi if is_hi else takeaway_en,
        "merchant_takeaway_hinglish": takeaway_hi,
        "merchant_takeaway_english": takeaway_en,
        "sandbox_simulation_notice": "Synthetic scenario receipt only; no real payment or loan execution occurred.",
    }


def run_interactive_scenario(
    *,
    scenario_id: str,
    merchant_profile: dict[str, Any],
    history_df: Any,
    forecaster: Any,
    underwriter: Any,
    autopilot: Any,
    ledger: Any,
    dlg_tracker: Any,
    kfs_pdf_cache: dict[str, bytes],
    forecaster_metrics: dict[str, Any],
    underwriter_metrics: dict[str, Any],
    dpdp_snapshot: dict[str, Any],
    invoice_pdf_bytes: bytes | None,
    opening_cash_inr: float | None = None,
    mdr_policy_mode: str = "CURRENT_ZERO_MDR",
    language: str = "hinglish",
    alerts_sent_today: int = 0,
) -> dict[str, Any]:
    """Execute one of the 6 named interactive scenarios deterministically end-to-end."""
    sid = (scenario_id or "NORMAL_CYCLE").strip().upper()
    if sid not in SCENARIO_PRESETS:
        raise ValueError(f"Unknown scenario_id '{scenario_id}'. Valid options: {sorted(SCENARIO_PRESETS)}")
    preset = SCENARIO_PRESETS[sid]

    supplier_hist = (
        {"observed_past_payouts": 0, "days_since_first_seen": 1, "historical_avg_invoice_inr": 0.0}
        if preset["simulate_collusion_shell"]
        else None
    )

    pipeline_out = run_treasury_pipeline(
        merchant_profile=merchant_profile,
        history_df=history_df,
        forecaster=forecaster,
        underwriter=underwriter,
        autopilot=autopilot,
        ledger=ledger,
        dlg_tracker=dlg_tracker,
        kfs_pdf_cache=kfs_pdf_cache,
        portfolio_el_pct=float(underwriter_metrics["portfolio_expected_loss_pct"]),
        opening_cash_inr=opening_cash_inr,
        invoice_pdf_bytes=invoice_pdf_bytes,
        facility_type=str(preset["facility_type"]),
        requested_dlg_cover_pct=float(preset["requested_dlg_cover_pct"]),
        mdr_policy_mode=mdr_policy_mode,
        language=language,
        alerts_sent_today=alerts_sent_today,
        supplier_history=supplier_hist,
        demand_shock_pct=float(preset["demand_shock_pct"]),
        buyer_extra_delay_days=int(preset["buyer_extra_delay_days"]),
    )

    # Compute Slow-Day Shield simulation synced to this scenario's daily inflow & P10 floor
    weekday_p10 = float(merchant_profile.get("weekday_floor_p10", 16000.0))
    daily_series = [float(d["p50_inflow_inr"]) for d in (pipeline_out["cashflow_cliff"].get("forecast_14d") or [])]
    if not daily_series:
        daily_series = [float(preset["daily_collection_override_inr"])] * 7
    elif sid == "MONSOON_BANDH_SLUMP_35" and len(daily_series) >= 4:
        daily_series[2] = 3200.0
        daily_series[3] = 2900.0

    drawdown_basis = max(15000.0, float(pipeline_out["liquidity_waterfall"]["residual_gap_after_recovery_inr"]) or 45000.0)
    slow_day_shield = simulate_flex_edi_slow_day_shield(
        daily_sales_series=daily_series,
        weekday_floor_p10=weekday_p10,
        drawdown_plus_cost_inr=drawdown_basis,
        flex_sweep_pct=8.0,
    )

    # Build Relationship-Safe Buyer Reminder
    cadence_streams = (pipeline_out.get("cadence") or {}).get("streams") or []
    overdue_s = next((s for s in cadence_streams if s.get("status") == "MISSING_EXPECTED_INFLOW"), None)
    cbc = pipeline_out.get("collect_before_credit") or {}
    if overdue_s:
        reminder = build_relationship_safe_reminder(
            merchant_name=str(merchant_profile.get("shop_name", merchant_profile["merchant_id"])),
            buyer_name=str(overdue_s["counterparty"]),
            amount_inr=float(overdue_s["avg_amount_inr"]),
            days_overdue=int(overdue_s["days_overdue"]),
            cadence_days_mean=float(overdue_s["cadence_days_mean"]),
            upi_uri_preview=str(cbc.get("upi_payment_uri_preview") or f"upi://pay?pa={str(merchant_profile['merchant_id']).lower()}.store@pthdfc"),
            language=language,
        )
    else:
        reminder = None

    zero_debt_win = build_zero_debt_win_receipt(
        scenario_id=sid,
        pipeline_out=pipeline_out,
        language=language,
    )

    audit_integrity = ledger.verify_integrity()
    return {
        "version": "9.0.0",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "data_origin": "SYNTHETIC_SANDBOX_SIMULATION",
        "real_funds_moved": False,
        "scenario": preset,
        "pipeline": pipeline_out,
        "slow_day_shield": slow_day_shield,
        "relationship_safe_reminder": reminder,
        "zero_debt_win": zero_debt_win,
        "judge_inspector": {
            "forecaster_calibration": {
                "tcp_calibrated_coverage": forecaster_metrics.get("tcp_calibrated_coverage"),
                "raw_quantile_coverage": forecaster_metrics.get("raw_quantile_coverage"),
                "target_coverage": forecaster_metrics.get("target_coverage"),
                "test_rows": forecaster_metrics.get("test_rows"),
            },
            "underwriter_calibration": {
                "underwriting_roc_auc": underwriter_metrics.get("underwriting_roc_auc"),
                "ks_statistic": underwriter_metrics.get("ks_statistic"),
                "brier_score": underwriter_metrics.get("brier_score"),
                "expected_calibration_error": underwriter_metrics.get("expected_calibration_error"),
                "portfolio_expected_loss_pct": underwriter_metrics.get("portfolio_expected_loss_pct"),
                "model_benchmark": underwriter_metrics.get("model_benchmark"),
            },
            "policy_gates": (pipeline_out.get("decision") or {}).get("gates", []),
            "audit_integrity": audit_integrity,
            "dpdp_readiness": {
                "operation_scope": dpdp_snapshot.get("operation_scope"),
                "consents_count": len(dpdp_snapshot.get("consents") or {}),
                "data_localization_region": dpdp_snapshot.get("data_localization_region"),
            },
        },
    }


def build_readiness_summary_export(sim_result: dict[str, Any]) -> dict[str, Any]:
    """
    Build a clean, judge-ready JSON & Markdown executive summary of the current scenario run,
    explicitly stamped as synthetic/sandbox simulation data.
    """
    sc = sim_result["scenario"]
    pipe = sim_result["pipeline"]
    wf = pipe["liquidity_waterfall"]
    dec = pipe.get("decision") or {}
    zdw = sim_result["zero_debt_win"]
    ji = sim_result["judge_inspector"]
    fc = ji["forecaster_calibration"]
    uw = ji["underwriter_calibration"]
    td = (pipe.get("four_truth") or {}).get("truth_domains") or {}

    gates_md = "\n".join(
        f"| `{g['gate']}` | {'PASS' if g['passed'] else 'BLOCKED'} | {g['detail']} |"
        for g in (ji.get("policy_gates") or [])
    ) or "| (none) | SKIPPED | No invoice evaluated |"

    markdown = f"""# Paytm Galla Autopilot v9.0.0 - Risk & Readiness Scenario Summary

> **Simulation Boundary Notice:** Generated from **synthetic / sandbox simulation data** (`{sim_result['data_origin']}`). Real funds moved: **`{sim_result['real_funds_moved']}`**. No live Paytm production API, Soundbox fleet stream, lender sanction, or bank transfer was invoked.

## 1. Run Metadata
- **Generated (UTC):** `{sim_result['generated_utc']}`
- **Merchant:** {pipe['shop_name']} (`{pipe['merchant_id']}`)
- **Scenario Preset:** **{sc['label']}** (`{sc['id']}`) - {sc['description']}
- **LLM Calls on Financial Path:** `{pipe['llm_calls_used']}` (100% deterministic financial/regulatory logic)
- **End-to-End Pipeline Time:** `{pipe['total_pipeline_ms']} ms`

## 2. Merchant Liquidity & Zero-Debt Outcome
- **Visible Bank Cash:** Rs.{wf['visible_bank_cash_inr']:,.2f}
- **Spendable UTR-Settled Cash:** Rs.{wf['settled_utr_treasury_cash_inr']:,.2f} (Unsettled excluded: Rs.{wf['unsettled_excluded_inr']:,.2f})
- **Supplier Invoice Payable:** Rs.{wf['invoice_payable_inr']:,.2f} (Potential early cash discount: Rs.{wf['potential_discount_savings_inr']:,.2f})
- **Cash-Cliff Gap Before Recovery:** Rs.{wf['gap_before_recovery_inr']:,.2f}
- **Recoverable Overdue Buyer Cash (0% Interest):** Rs.{wf['recoverable_buyer_cash_inr']:,.2f}
- **Residual Gap After 0% Recovery:** Rs.{wf['residual_gap_after_recovery_inr']:,.2f}
- **Decision Outcome:** `{dec.get('decision', 'NO_CREDIT_NEEDED')}` - {dec.get('reason', 'No credit required')}
- **Zero-Debt Win Status:** **{zdw['badge']}** - {zdw['headline']} (Protected/Avoided: Rs.{zdw['debt_avoided_or_blocked_inr']:,.2f})

## 3. Four-Truth Separation & Regulatory Guards
- **Payment Truth (Confirmed Success):** Rs.{td.get('payment_truth_success_inr', 0.0):,.2f}
- **Soundbox Device Truth (Silent Audio on Paid Txns):** {td.get('device_soundbox_silent_on_success', 0)} (never marked failed)
- **Bank Settlement Truth (UTR Confirmed / Batch Pending):** Rs.{td.get('settlement_confirmed_utr_inr', 0.0):,.2f} / Rs.{td.get('settlement_batch_pending_inr', 0.0):,.2f}
- **Versioned UPI MDR Mode:** `{pipe['mdr_policy']['policy_mode']}` (Rs.{pipe['mdr_policy']['mdr_inr']:.2f} on Rs.5,000 P2M ticket; customer surcharge prohibited)

## 4. Eight-Gate Policy Trace (G1 - G8)
| Policy Gate | Status | Deterministic Evidence |
| :--- | :---: | :--- |
{gates_md}

## 5. Synthetic Model Calibration & Audit Proof
- **14-Day Temporal Conformal Forecaster:** Empirical coverage `{fc.get('tcp_calibrated_coverage')}` vs target `{fc.get('target_coverage')}` across `{fc.get('test_rows')}` synthetic holdout merchant-days.
- **Cash-Flow Underwriter (Synthetic Holdout):** ROC-AUC `{uw.get('underwriting_roc_auc')}` | KS `{uw.get('ks_statistic')}` | Brier `{uw.get('brier_score')}` | ECE `{uw.get('expected_calibration_error')}` | Baseline EL `{uw.get('portfolio_expected_loss_pct')}%`.
- **Tamper-Evident Audit Ledger:** Valid=`{ji['audit_integrity'].get('valid')}` | Events=`{ji['audit_integrity'].get('total_events')}` | Merkle Root=`{ji['audit_integrity'].get('merkle_root', '')}`
- **Ensemble Blend Note:** GBDT weight `{(uw.get('model_benchmark') or {}).get('gbdt_blend_weight', 0.2)}` / Linear weight `{(uw.get('model_benchmark') or {}).get('linear_blend_weight', 0.8)}` (selected on calibration fold to avoid small-sample tree overfitting on 450 synthetic stores).
- **DPDP Readiness:** `{ji['dpdp_readiness'].get('operation_scope')}` ({ji['dpdp_readiness'].get('consents_count')} granular consent scopes configured).

## 6. Time-Consistent Pilot Gates (Day-45 Observable vs. Day-120 Vintage)
- **Day-45 Pilot Gate (Days 1-14 Shadow, Days 15-45 Live A/B):** `>= 18%` recovery/discount conversion AND `7+ DPD Early Payment Default (EPD) < 2.0%` (auto-rollback if `EPD > 2.5%`).
- **Day-120 Vintage Scale Gate:** `90+ DPD Expected Loss < 3.5%` (auto-rollback if `> 4.2%`, preserving an 80 bps safety buffer below RBI's 5.0% closed-end DLG cap).
"""

    return {
        "filename_json": f"galla_v9_readiness_{pipe['merchant_id']}_{sc['id'].lower()}.json",
        "filename_md": f"galla_v9_readiness_{pipe['merchant_id']}_{sc['id'].lower()}.md",
        "data_origin": sim_result["data_origin"],
        "real_funds_moved": False,
        "summary_json": {
            "version": "9.0.0",
            "data_origin": sim_result["data_origin"],
            "real_funds_moved": False,
            "generated_utc": sim_result["generated_utc"],
            "merchant_id": pipe["merchant_id"],
            "shop_name": pipe["shop_name"],
            "scenario": sc,
            "liquidity_waterfall": wf,
            "decision": {
                "code": dec.get("decision"),
                "reason": dec.get("reason"),
                "financial_execution_performed": False,
                "kfs_pdf_url": dec.get("kfs_pdf_url"),
            },
            "zero_debt_win": zdw,
            "mdr_policy": pipe["mdr_policy"],
            "judge_inspector": ji,
        },
        "summary_markdown": markdown,
    }
