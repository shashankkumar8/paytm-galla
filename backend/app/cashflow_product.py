"""Merchant-facing cashflow plan composition and scenario logic for Galla v8.

This module deliberately separates observed/baseline cashflow from hypothetical
receivable-recovery scenarios. A late receivable is never treated as cash until an
authoritative bank/settlement event is reconciled by an approved integration.
"""
from __future__ import annotations

import math
from typing import Any


def _money(value: Any, field: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{field} must be a finite non-negative amount")
    return round(number, 2)


def apply_receivable_scenario(
    forecast: dict[str, Any],
    *,
    recovery_amount_inr: float,
    recovery_day: int = 1,
) -> dict[str, Any]:
    """Apply a clearly hypothetical receipt to forecast balances from a chosen day.

    This does not mutate the baseline forecast or record a real payment. Day 1 means
    the receipt is assumed to arrive before that day's projected closing balance.
    """
    amount = _money(recovery_amount_inr, "recovery_amount_inr")
    if not isinstance(recovery_day, int) or recovery_day < 1 or recovery_day > 14:
        raise ValueError("recovery_day must be an integer from 1 to 14")

    buffer_amount = _money(forecast.get("minimum_cash_buffer_inr", 0), "minimum_cash_buffer_inr")
    days = forecast.get("forecast_14d") or []
    if not days:
        raise ValueError("forecast_14d is required to run a recovery scenario")

    adjusted_days: list[dict[str, Any]] = []
    min_adjusted_p10: float | None = None
    first_shortfall_date: str | None = None
    max_shortfall = 0.0
    for row in days:
        copied = dict(row)
        offset = int(copied.get("day_offset", 0))
        applied = amount if offset >= recovery_day else 0.0
        copied["scenario_recovery_inr"] = round(applied, 2)
        copied["scenario_p10_balance_inr"] = round(float(copied["projected_p10_balance_inr"]) + applied, 2)
        copied["scenario_p50_balance_inr"] = round(float(copied["projected_p50_balance_inr"]) + applied, 2)
        p10_balance = float(copied["scenario_p10_balance_inr"])
        min_adjusted_p10 = p10_balance if min_adjusted_p10 is None else min(min_adjusted_p10, p10_balance)
        shortfall = max(0.0, buffer_amount - p10_balance)
        max_shortfall = max(max_shortfall, shortfall)
        if shortfall > 0 and first_shortfall_date is None:
            first_shortfall_date = str(copied.get("date"))
        adjusted_days.append(copied)

    baseline_gap = _money(forecast.get("working_capital_gap_inr", 0), "working_capital_gap_inr")
    scenario_gap = round(max_shortfall, 2)
    return {
        "assumption_only": True,
        "recovery_amount_inr": amount,
        "recovery_day": recovery_day,
        "baseline_gap_inr": baseline_gap,
        "scenario_gap_inr": scenario_gap,
        "gap_reduction_inr": round(max(0.0, baseline_gap - scenario_gap), 2),
        "scenario_cliff_date": first_shortfall_date,
        "scenario_minimum_p10_balance_inr": round(float(min_adjusted_p10 or 0.0), 2),
        "forecast_14d": adjusted_days,
        "disclaimer": "Hypothetical recovery only. Baseline cash is unchanged until an authorised payment/settlement record confirms receipt.",
    }


def build_cashflow_plan(
    *,
    merchant: dict[str, Any],
    forecast: dict[str, Any],
    cadence: dict[str, Any],
    scenario_recovery_inr: float = 0.0,
    scenario_recovery_day: int = 1,
) -> dict[str, Any]:
    """Compose forecast, recurring counterparty signals and a safe action sequence."""
    overdue = [dict(row) for row in cadence.get("streams", []) if row.get("direction") == "INFLOW" and row.get("status") == "MISSING_EXPECTED_INFLOW"]
    upcoming_receivables = [dict(row) for row in cadence.get("streams", []) if row.get("direction") == "INFLOW" and row.get("status") == "EXPECTED_INFLOW"]
    obligations = [dict(row) for row in cadence.get("streams", []) if row.get("direction") == "OUTFLOW" and row.get("status") == "UPCOMING_RECURRING_OBLIGATION"]

    overdue_total = round(sum(_money(row.get("avg_amount_inr", 0), "overdue amount") for row in overdue), 2)
    baseline_gap_raw = _money(forecast.get("working_capital_gap_inr", 0), "working_capital_gap_inr")
    opening_cash_provided = bool(merchant.get("opening_cash_provided", True))
    if opening_cash_provided:
        baseline_gap: float | None = baseline_gap_raw
        if scenario_recovery_inr == 0.0 and overdue_total > 0 and baseline_gap > 0:
            scenario_recovery_inr = min(overdue_total, baseline_gap)
        scenario_recovery_inr = min(_money(scenario_recovery_inr, "scenario_recovery_inr"), overdue_total)
        scenario = apply_receivable_scenario(
            forecast,
            recovery_amount_inr=scenario_recovery_inr,
            recovery_day=scenario_recovery_day,
        )
        safe_to_spend: float | None = _money(forecast.get("safe_to_spend_today_inr", 0), "safe_to_spend_today_inr")
    else:
        # A zero-filled opening balance is not evidence of a zero bank balance. Do not
        # turn it into a misleading cash cliff, borrowing need or safe-to-spend figure.
        baseline_gap = None
        safe_to_spend = None
        scenario = {
            "available": False,
            "assumption_only": True,
            "recovery_amount_inr": 0.0,
            "recovery_day": scenario_recovery_day,
            "baseline_gap_inr": None,
            "scenario_gap_inr": None,
            "gap_reduction_inr": None,
            "scenario_cliff_date": None,
            "forecast_14d": [],
            "disclaimer": "Add a verified opening balance before comparing a receivable recovery against the cashflow gap.",
        }

    history_days = int(merchant.get("history_days", 0) or 0)
    if history_days < 14:
        data_depth = "THIN_HISTORY"
        data_note = "Fewer than 14 days of history. Treat this as a planning hint and verify obligations manually."
    elif history_days < 28:
        data_depth = "DEVELOPING_HISTORY"
        data_note = "History is still developing. The forecast applies a conservative cold-start adjustment."
    else:
        data_depth = "ESTABLISHED_DEMO_HISTORY"
        data_note = "The demo history is long enough for the bundled model, but production performance still requires partner validation."

    if not opening_cash_provided:
        recommendation = "INPUT_REQUIRED"
        recommendation_title = "Add a verified available balance first"
        recommendation_reason = "Settlement history does not reveal the merchant's current bank/settled cash. Galla will not infer a cash gap or safe-to-spend amount until a current balance is entered and verified by the merchant."
    elif baseline_gap <= 0:
        recommendation = "HOLD_STEADY"
        recommendation_title = "No modelled cash cliff in this plan"
        recommendation_reason = "Keep the planned reserve and reforecast when a new invoice or receipt is recorded. This is not a credit eligibility decision."
    elif overdue_total > 0:
        recommendation = "COLLECT_BEFORE_CREDIT"
        recommendation_title = "Review overdue receivables before new borrowing"
        recommendation_reason = "The merchant has a modelled shortfall and recurring buyer inflows that are late. Contact the buyer and reforecast only after receipt is verified."
    else:
        recommendation = "VERIFY_AND_PREPARE_PARTNER_REVIEW"
        recommendation_title = "Verify commitments, then discuss the residual gap"
        recommendation_reason = "No overdue recurring buyer inflow was found in the available sample. Confirm all payables and available cash before requesting a regulated lender review."

    return {
        "product": "Galla Cashflow Plan",
        "version": "8.0.0",
        "merchant": {
            "merchant_id": str(merchant.get("merchant_id", "")),
            "shop_name": str(merchant.get("shop_name", "Merchant")),
            "segment": str(merchant.get("segment", "UNKNOWN")),
            "city": str(merchant.get("city", "")),
        },
        "baseline": {
            "opening_cash_inr": round(float(forecast.get("opening_cash_inr", 0)), 2),
            "minimum_cash_buffer_inr": round(float(forecast.get("minimum_cash_buffer_inr", 0)), 2),
            "safe_to_spend_today_inr": safe_to_spend,
            "working_capital_gap_inr": baseline_gap,
            "cash_position_ready": opening_cash_provided,
            "cliff_detected": bool(forecast.get("cliff_detected")) if opening_cash_provided else None,
            "cliff_date": forecast.get("cliff_date") if opening_cash_provided else None,
            "minimum_p10_balance_inr": round(float(forecast.get("minimum_p10_balance_inr", 0)), 2) if opening_cash_provided else None,
            "status_band": str(forecast.get("status_band", "UNKNOWN")) if opening_cash_provided else "INPUT_REQUIRED",
        },
        "receivables": {
            "overdue_count": len(overdue),
            "overdue_amount_ceiling_inr": overdue_total,
            "items": overdue,
            "upcoming_items": upcoming_receivables,
            "counted_as_cash_in_baseline": False,
            "source": str(cadence.get("source", "SYNTHETIC_DEMO_COUNTERPARTY_STREAMS")),
            "import_summary": cadence.get("import_summary"),
            "note": (
                "No buyer-ledger or receivables file was supplied. Settlement history alone cannot prove that a buyer owes money."
                if cadence.get("source") == "NO_RECEIVABLE_LEDGER_UPLOADED"
                else "Merchant-uploaded invoice balances are unverified claims. Confirm the invoice, dispute status and actual receipt before treating any amount as recoverable cash."
                if cadence.get("source") == "MERCHANT_UPLOADED_RECEIVABLE_LEDGER"
                else "These are recurrence-based synthetic demo signals, not verified receivables, invoices or promises to pay."
            ),
        },
        "upcoming_obligations": {
            "count": len(obligations),
            "amount_inr": round(sum(float(x.get("avg_amount_inr", 0)) for x in obligations), 2),
            "items": obligations,
        },
        "recommendation": {
            "code": recommendation,
            "title": recommendation_title,
            "reason": recommendation_reason,
        },
        "recovery_scenario": scenario,
        "data_quality": {
            "history_days": history_days,
            "depth": data_depth,
            "cold_start_adjustment_applied": bool(forecast.get("cold_start_conservatism_applied")),
            "note": data_note,
            "training_data_provenance": "SYNTHETIC_DEMO_PANEL; uploaded merchant history is user-provided inference input and is not used to retrain the model in this prototype.",
            "merchant_data_source": str("USER_UPLOADED_SETTLEMENT_HISTORY" if str(merchant.get("merchant_id", "")).startswith("CUSTOM_") else "SYNTHETIC_DEMO_MERCHANT"),
            "opening_cash_provided": opening_cash_provided,
        },
        "model": {
            "name": "Quantile Gradient Boosting + temporal calibration",
            "outputs": ["P10", "P50", "P90"],
            "forecast_days": 14,
            "validation_scope": "Synthetic chronological holdout only; not independently validated on Paytm production data.",
        },
        "forecast_14d": forecast.get("forecast_14d", []),
        "guardrails": [
            "A late buyer inflow is not counted as cash until reconciled.",
            "A cash-gap decision is withheld until current opening cash is explicitly provided.",
            "The ML forecast never changes an authoritative payment or settlement status.",
            "Galla does not approve credit, quote live lender pricing, or move funds.",
            "Only a regulated lender makes the credit decision and issues the statutory KFS.",
        ],
    }
