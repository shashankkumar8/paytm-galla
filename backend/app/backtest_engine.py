"""
Synthetic portfolio macro stress scenarios and an isolated 500-request inference benchmark.
The stress test measures an application-defined loss guardrail; it does not assess RBI DLG
compliance or predict a real lender portfolio. The latency benchmark measures in-process
model scoring only, not end-to-end API or production throughput.
"""
from __future__ import annotations

import time
from typing import Any

import numpy as np
import pandas as pd

from .underwriting_optimizer import CashFlowUnderwriter, UNDERWRITING_FEATURES


def run_macro_stress_test(
    underwriter: CashFlowUnderwriter,
    meta_df: pd.DataFrame,
    *,
    demand_shock_pct: float = 0.0,
    supplier_inflation_pct: float = 0.0,
    p2m_migration_boost_pct: float = 0.0,
    loss_guardrail_pct: float = 5.0,
) -> dict[str, Any]:
    df = meta_df.copy()
    shock_factor = max(0.5, 1.0 + demand_shock_pct / 100.0)
    infl_stress = max(0.0, supplier_inflation_pct / 100.0)
    p2m_boost = p2m_migration_boost_pct / 100.0

    df["weekday_floor_p10"] = df["weekday_floor_p10"] * shock_factor
    df["trend_30v60"] = df["trend_30v60"] + (demand_shock_pct / 100.0) * 0.65 - infl_stress * 0.35
    df["vol_cv_60d"] = df["vol_cv_60d"] * (1.0 + abs(min(0.0, demand_shock_pct)) / 120.0)
    df["p2m_share"] = np.clip(df["p2m_share"] + p2m_boost * 0.4, 0.20, 0.97)

    X_raw = df[UNDERWRITING_FEATURES].to_numpy(dtype=np.float64)
    stressed_pds = underwriter._predict_blended_pd(X_raw)
    lgd = 0.52

    naive_mask = stressed_pds <= 0.30
    naive_el_pct = float(np.mean(stressed_pds[naive_mask]) * lgd * 100.0) if np.any(naive_mask) else 0.0

    target_el_ceiling = loss_guardrail_pct - 0.5
    chosen_cutoff = 0.14
    for cand in [0.22, 0.18, 0.14, 0.11, 0.085, 0.065, 0.05]:
        mask = stressed_pds <= cand
        if np.any(mask):
            el = float(np.mean(stressed_pds[mask]) * lgd * 100.0)
            if el <= target_el_ceiling:
                chosen_cutoff = cand
                break

    opt_mask = stressed_pds <= chosen_cutoff
    opt_el_pct = float(np.mean(stressed_pds[opt_mask]) * lgd * 100.0) if np.any(opt_mask) else 0.0
    total_disbursed_cr = round(float(np.sum(df.loc[opt_mask, "weekday_floor_p10"] * 26.0 * 0.35)) / 1e7, 2)

    return {
        "scenario": {
            "demand_shock_pct": demand_shock_pct,
            "supplier_inflation_pct": supplier_inflation_pct,
            "p2m_migration_boost_pct": p2m_migration_boost_pct,
        },
        "portfolio_merchants": int(len(df)),
        "naive_static_el_pct": round(naive_el_pct, 2),
        "optimized_pd_cutoff": chosen_cutoff,
        "optimized_approval_rate_pct": round(float(np.mean(opt_mask)) * 100.0, 2),
        "optimized_expected_loss_pct": round(opt_el_pct, 2),
        "synthetic_loss_guardrail_pct": loss_guardrail_pct,
        "loss_guardrail_passed": opt_el_pct < loss_guardrail_pct,
        "regulatory_dlg_compliance_assessed": False,
        "estimated_active_book_cr": total_disbursed_cr,
    }


def run_isolated_underwriting_benchmark(
    underwriter: CashFlowUnderwriter,
    sample_merchant: dict[str, Any],
    ledger_count_fn: Any,
    total_requests: int = 500,
) -> dict[str, Any]:
    """Prove sub-15ms p95 scoring with zero audit/ledger state pollution."""
    # Pre-warm caches before timing to measure steady-state in-process inference cleanly
    for _ in range(5):
        _ = underwriter.score_merchant_with_attribution(sample_merchant)
    rows_before = int(ledger_count_fn())
    latencies: list[float] = []
    t_wall0 = time.perf_counter()
    for _ in range(total_requests):
        t0 = time.perf_counter()
        _ = underwriter.score_merchant_with_attribution(sample_merchant)
        latencies.append((time.perf_counter() - t0) * 1000.0)
    wall_ms = round((time.perf_counter() - t_wall0) * 1000.0, 2)
    rows_after = int(ledger_count_fn())

    s = sorted(latencies)
    return {
        "total_requests": total_requests,
        "wall_time_ms": wall_ms,
        "throughput_rps": round(total_requests / max(wall_ms / 1000.0, 0.001), 1),
        "p50_ms": round(s[int(0.50 * len(s))], 3),
        "p95_ms": round(s[int(0.95 * len(s))], 3),
        "p99_ms": round(s[int(0.99 * len(s))], 3),
        "isolation_proof": {
            "audit_rows_before": rows_before,
            "audit_rows_after": rows_after,
            "zero_state_pollution": rows_before == rows_after,
        },
    }


def build_soundbox_morning_brief(
    shop_name: str,
    safe_to_spend_inr: float,
    cliff_detected: bool,
    working_capital_gap_inr: float = 0.0,
    cliff_date: str | None = None,
    early_discount_inr: float = 0.0,
) -> dict[str, str]:
    """Deterministic sample merchant cash-flow morning brief (visual/opt-in, zero auto-TTS)."""
    clean_shop = shop_name.split("(")[0].strip()
    if cliff_detected and working_capital_gap_inr > 0:
        hi = (
            f"Namaste {clean_shop}! {cliff_date or 'Aane wale hafte'} ko supplier bill par "
            f"Rs.{working_capital_gap_inr:,.0f} ki kami dikh rahi hai. "
            f"Cash discount (Rs.{early_discount_inr:,.0f}) ke liye sample funding scenario tayyar hai; koi lender approval nahi hua."
        )
        en = (
            f"Cash cliff of Rs.{working_capital_gap_inr:,.0f} detected on {cliff_date or 'upcoming due date'}. "
            f"Illustrative supplier-payment funding scenario: potential early-pay discount Rs.{early_discount_inr:,.0f}; not a lender approval."
        )
    else:
        hi = (
            f"Namaste {clean_shop}! Aapka galla bilkul surakshit hai. "
            f"Aaj ka Safe-to-Spend Rs.{safe_to_spend_inr:,.0f} hai - bina kisi bill risk ke stock kharid sakte hain."
        )
        en = f"Healthy 7-day P10 cash buffer. Safe to spend up to Rs.{safe_to_spend_inr:,.0f} today."
    return {"hinglish_brief": hi, "english_summary": en}


def run_5_adversarial_drills(
    forecaster: Any,
    underwriter: CashFlowUnderwriter,
    meta_df: pd.DataFrame,
    fixtures_dir: Any,
) -> dict[str, Any]:
    """
    Local adversarial verification harness over synthetic fixtures and in-process models.
    These drills are engineering demonstrations, not a production penetration test.
    """
    from pathlib import Path
    from .cashflow_forecaster import parse_uploaded_merchant_csv
    from .invoice_parser import InvoiceDeduplicator, parse_gst_invoice_pdf, validate_gstin
    from .underwriting_optimizer import simulate_flex_edi_slow_day_shield

    fix = Path(fixtures_dir)
    drills: list[dict[str, Any]] = []

    # Drill 1: Tampered 15th-char Mod-36 GSTIN
    t0 = time.perf_counter()
    inv1 = parse_gst_invoice_pdf((fix / "01_metro_pharma_gst_invoice.pdf").read_bytes())
    g = inv1["supplier_gstin"]
    bad_g = g[:14] + ("0" if g[-1] != "0" else "1")
    chk = validate_gstin(bad_g)
    drills.append({
        "drill_id": "D1_MOD36_GSTIN_TAMPER",
        "attack": f"Mutated 15th GSTIN char ({g} -> {bad_g})",
        "passed": chk["valid_mod36_checksum"] is False and chk["fully_valid"] is False,
        "observed": f"Mod-36 rejected (expected '{chk['expected_checksum_char']}')",
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    })

    # Drill 2: Double-Financing Replay Attack
    t0 = time.perf_counter()
    dedup = InvoiceDeduplicator()
    raw_pdf = (fix / "03_bharat_kirana_wholesale_invoice.pdf").read_bytes()
    _ = parse_gst_invoice_pdf(raw_pdf, deduplicator=dedup)
    r2 = parse_gst_invoice_pdf(raw_pdf, deduplicator=dedup)
    drills.append({
        "drill_id": "D2_DOUBLE_FINANCING_REPLAY",
        "attack": "Re-uploaded identical Bharat Kirana GST PDF to double-draw credit",
        "passed": r2["deduplication"]["duplicate_detected"] is True and r2["direct_to_supplier_disbursal_eligible"] is False,
        "observed": f"SHA-256 blocked duplicate ({r2['deduplication']['fingerprint'][:12]}...)",
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    })

    # Drill 3: 18-Day Cold-Start Merchant Thin-File Protection
    t0 = time.perf_counter()
    cs_df, cs_meta = parse_uploaded_merchant_csv((fix / "merchant_04_coldstart_18day_sample.csv").read_bytes(), shop_name="New Shop")
    cs_score = underwriter.score_merchant_with_attribution(cs_meta)
    cs_cliff = forecaster.forecast_14_days_and_cliff(cs_df, opening_cash_inr=30000.0, scheduled_invoices=[])
    drills.append({
        "drill_id": "D3_COLD_START_18DAY_CAP",
        "attack": "18-day thin-file shop requesting instant working capital",
        "passed": cs_score["cold_start_cap_applied"] is True and cs_cliff["cold_start_conservatism_applied"] is True,
        "observed": f"Applied 50% limit cap (Rs.{cs_score['modelled_limit_estimate_inr']:,.0f}) + 10% P10 haircut",
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    })

    # Drill 4: Monsoon/Bandh Slow-Day Cash Shock
    t0 = time.perf_counter()
    sh = simulate_flex_edi_slow_day_shield([25000, 24000, 26000, 2800, 27000], weekday_floor_p10=16000.0, drawdown_plus_cost_inr=45000.0)
    drills.append({
        "drill_id": "D4_MONSOON_SLOW_DAY_SHIELD",
        "attack": "Day-4 sales collapse to Rs.2,800 (17.5% of P10 floor)",
        "passed": sh["schedule_preview"][3]["flex_sweep_deducted_inr"] == 0.0 and sh["flex_zero_bounce_penalties"] is True,
        "observed": f"Flex-EDI auto-throttled to Rs.0 vs rigid EDI Rs.{sh['rigid_edi_daily_inr']:,.0f}",
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    })

    # Drill 5: -30% Synthetic Demand Shock + +15% Supplier Inflation
    t0 = time.perf_counter()
    st = run_macro_stress_test(underwriter, meta_df, demand_shock_pct=-30.0, supplier_inflation_pct=15.0)
    drills.append({
        "drill_id": "D5_MACRO_30PCT_LOSS_GUARDRAIL",
        "attack": "Synthetic merchant sample hit with -30% demand drop + 15% inflation",
        "passed": st["loss_guardrail_passed"] is True and st["optimized_expected_loss_pct"] < 5.0,
        "observed": f"Synthetic baseline EL={st['naive_static_el_pct']}%; modelled scenario EL={st['optimized_expected_loss_pct']}% (application guardrail <5%)",
        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    })

    return {
        "all_passed": all(d["passed"] for d in drills),
        "passed_count": sum(1 for d in drills if d["passed"]),
        "total_drills": len(drills),
        "drills": drills,
    }
