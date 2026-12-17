"""
Paytm Galla Autopilot v9.0.0 Test Suite (14 Tests):
Verifies all 6 interactive stress/compliance scenarios, Relationship-Safe reminders,
Zero-Debt Win receipts, 3-truth Soundbox Munim payload, One-Click JSON/Markdown
readiness exports, Judge Inspector drawer & Merchant-First UI hygiene.
"""
from __future__ import annotations

import ast
import re
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.kfs_and_governance import FrozenDLGPortfolioTracker, GallaAuditMerkleLedger, GallaDPDPConsentVault
from app.scenario_simulator import (
    SCENARIO_PRESETS,
    build_readiness_summary_export,
    build_relationship_safe_reminder,
    list_scenario_presets,
    run_interactive_scenario,
)
from app.treasury_autopilot import ScopedTreasuryAutopilot

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
FIXTURES = ROOT / "fixtures"


class _DeterministicForecaster:
    def forecast_14_days_and_cliff(self, history_df, opening_cash_inr, scheduled_invoices, demand_shock_pct=0.0):
        mult = max(0.35, 1.0 + demand_shock_pct / 100.0)
        inflow_4d = 46000.0 * mult
        due_sum = sum(float(i.get("amount_inr", 0.0)) for i in scheduled_invoices)
        gap = max(0.0, due_sum - opening_cash_inr - inflow_4d)
        safe = round(max(0.0, opening_cash_inr + inflow_4d - due_sum), 2) if gap == 0 else 0.0
        days = [
            {
                "date": f"2026-12-{16 + i:02d}",
                "day_offset": i + 1,
                "p10_inflow_inr": round(11500.0 * mult, 2),
                "p50_inflow_inr": round(16500.0 * mult, 2),
                "p90_inflow_inr": round(21500.0 * mult, 2),
                "payable_due_inr": due_sum if i == 3 else 0.0,
                "projected_p10_balance_inr": round(opening_cash_inr + (i + 1) * 11500.0 * mult - (due_sum if i >= 3 else 0.0), 2),
                "projected_p50_balance_inr": round(opening_cash_inr + (i + 1) * 16500.0 * mult - (due_sum if i >= 3 else 0.0), 2),
            }
            for i in range(14)
        ]
        return {
            "opening_cash_inr": opening_cash_inr,
            "demand_shock_pct": demand_shock_pct,
            "cliff_detected": gap > 0,
            "cliff_date": "2026-12-19" if gap > 0 else None,
            "working_capital_gap_inr": round(gap, 2),
            "safe_to_spend_today_inr": safe,
            "stacked_invoice_count": len(scheduled_invoices),
            "forecast_14d": days,
        }


class _DeterministicUnderwriter:
    def generate_illustrative_lender_offer_scenarios(self, merchant, requested_drawdown_inr, tenor_days=14, early_discount_savings_inr=0.0, direct_to_supplier_gstin=""):
        cost = round(requested_drawdown_inr * 0.0085, 2)
        return {
            "illustrative_lender_offer_scenarios": [{
                "lender_re_name": "Sample Partner RE C (Synthetic Offer)",
                "sanctioned_drawdown_inr": round(requested_drawdown_inr, 2),
                "tenor_days": tenor_days,
                "interest_rate_pa_pct": 14.0,
                "processing_fee_inr": 150.0,
                "interest_cost_inr": max(0.0, round(cost - 150.0, 2)),
                "total_credit_cost_inr": cost,
                "kfs_all_in_apr_pct": 21.5,
                "cooling_off_period_days": 3,
                "optimal_flex_sweep_pct": 8.0,
                "early_discount_savings_inr": round(early_discount_savings_inr, 2),
                "net_merchant_profit_inr": round(early_discount_savings_inr - cost, 2),
            }]
        }


def _run_preset(scenario_id: str, opening_cash: float = 55000.0, language: str = "hinglish", alerts_sent_today: int = 0) -> dict:
    auto = ScopedTreasuryAutopilot(Ed25519PrivateKey.generate())
    pdf_bytes = (FIXTURES / "01_metro_pharma_gst_invoice.pdf").read_bytes()
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "v9.db")
        return run_interactive_scenario(
            scenario_id=scenario_id,
            merchant_profile={"merchant_id": "M0000", "shop_name": "Sharma Medicos (Pharmacy)", "opening_cash": opening_cash, "weekday_floor_p10": 16000.0, "p2m_share": 0.78},
            history_df=None,
            forecaster=_DeterministicForecaster(),
            underwriter=_DeterministicUnderwriter(),
            autopilot=auto,
            ledger=led,
            dlg_tracker=FrozenDLGPortfolioTracker(),
            kfs_pdf_cache={},
            forecaster_metrics={"tcp_calibrated_coverage": 0.8035, "raw_quantile_coverage": 0.7789, "target_coverage": 0.8, "test_rows": 15000},
            underwriter_metrics={"underwriting_roc_auc": 0.8684, "ks_statistic": 0.6126, "brier_score": 0.1158, "expected_calibration_error": 0.049, "portfolio_expected_loss_pct": 2.23},
            dpdp_snapshot=GallaDPDPConsentVault().snapshot(),
            invoice_pdf_bytes=pdf_bytes,
            opening_cash_inr=opening_cash,
            language=language,
            alerts_sent_today=alerts_sent_today,
        )


def test_v9_01_all_six_scenario_presets_registered() -> None:
    presets = list_scenario_presets()
    ids = {p["id"] for p in presets}
    assert ids == {
        "NORMAL_CYCLE",
        "FESTIVAL_SURGE_40",
        "MONSOON_BANDH_SLUMP_35",
        "B2B_BUYER_7DAY_DELAY",
        "FAKE_COUSIN_GSTIN_COLLUSION",
        "REVOLVING_DLG_TOGGLE",
    }


def test_v9_02_normal_cycle_passes_all_8_gates_and_cuts_debt_via_recovery() -> None:
    res = _run_preset("NORMAL_CYCLE")
    assert res["version"] == "9.0.0"
    assert res["real_funds_moved"] is False
    assert res["pipeline"]["decision"]["sandbox_decision_passed"] is True
    assert len(res["judge_inspector"]["policy_gates"]) == 8
    assert res["zero_debt_win"]["win_type"] == "DEBT_SHRUNK_BY_RECOVERY"
    assert res["zero_debt_win"]["debt_avoided_or_blocked_inr"] == 38000.0


def test_v9_03_festival_surge_40_shrinks_working_capital_gap() -> None:
    norm = _run_preset("NORMAL_CYCLE")
    fest = _run_preset("FESTIVAL_SURGE_40")
    assert fest["pipeline"]["liquidity_waterfall"]["gap_before_recovery_inr"] < norm["pipeline"]["liquidity_waterfall"]["gap_before_recovery_inr"]


def test_v9_04_monsoon_bandh_slump_35_widens_gap_and_triggers_slow_day_shield() -> None:
    norm = _run_preset("NORMAL_CYCLE")
    slump = _run_preset("MONSOON_BANDH_SLUMP_35")
    assert slump["pipeline"]["liquidity_waterfall"]["gap_before_recovery_inr"] > norm["pipeline"]["liquidity_waterfall"]["gap_before_recovery_inr"]
    assert slump["slow_day_shield"]["flex_slow_days_shielded"] >= 2
    assert slump["slow_day_shield"]["flex_zero_bounce_penalties"] is True


def test_v9_05_buyer_7day_delay_escalates_overdue_days_and_relationship_tone() -> None:
    res = _run_preset("B2B_BUYER_7DAY_DELAY")
    rem = res["relationship_safe_reminder"]
    assert rem is not None
    assert rem["days_overdue"] == 12
    assert rem["tone"] == "POLITE_PRIORITY_FOLLOWUP"
    assert rem["requires_merchant_approval"] is True
    assert rem["real_message_sent"] is False


def test_v9_06_fake_cousin_gstin_collusion_blocked_by_g7_and_issues_win_receipt() -> None:
    res = _run_preset("FAKE_COUSIN_GSTIN_COLLUSION")
    assert res["pipeline"]["decision"]["decision"] == "ABORTED_ANTI_COLLUSION_REVIEW"
    assert res["zero_debt_win"]["win_type"] == "FRAUD_OR_COLLUSION_BLOCKED"
    assert res["zero_debt_win"]["achieved"] is True


def test_v9_07_revolving_dlg_toggle_blocked_by_g8_and_issues_compliance_receipt() -> None:
    res = _run_preset("REVOLVING_DLG_TOGGLE")
    assert res["pipeline"]["decision"]["decision"] == "ABORTED_REVOLVING_DLG_PROHIBITED"
    assert res["zero_debt_win"]["win_type"] == "NON_COMPLIANT_DLG_BLOCKED"
    assert res["zero_debt_win"]["achieved"] is True


def test_v9_08_relationship_safe_reminder_respects_grace_window() -> None:
    grace = build_relationship_safe_reminder(
        merchant_name="Sharma Medicos (Pharmacy)", buyer_name="City Clinic",
        amount_inr=38000.0, days_overdue=1, cadence_days_mean=7.0,
        upi_uri_preview="upi://pay?pa=m0000.store@pthdfc", language="english",
    )
    assert grace["tone"] == "WITHIN_GRACE_WINDOW"
    assert grace["send_recommended"] is False


def test_v9_09_soundbox_munim_includes_3_truth_separation_and_2day_nudge_cap() -> None:
    res = _run_preset("NORMAL_CYCLE", alerts_sent_today=2)
    sb = res["pipeline"]["soundbox_dual_display"]
    assert sb["nudge_budget"]["daily_low_priority_cap"] == 2
    assert sb["nudge_budget"]["remaining_today"] == 0
    tp = sb["truth_separation_panel"]
    assert "confirmed paid" in tp["payment_truth"]
    assert "silent audio" in tp["soundbox_alert_truth"]
    assert "UTR settled" in tp["bank_settlement_truth"]


def test_v9_10_readiness_summary_export_json_and_markdown_marked_synthetic() -> None:
    res = _run_preset("REVOLVING_DLG_TOGGLE", language="english")
    exp = build_readiness_summary_export(res)
    assert exp["data_origin"] == "SYNTHETIC_SANDBOX_SIMULATION"
    assert exp["real_funds_moved"] is False
    assert exp["filename_md"].endswith(".md")
    assert exp["filename_json"].endswith(".json")
    assert "synthetic / sandbox simulation data" in exp["summary_markdown"]
    assert "G8_RBI_PARA20_CLOSED_END_DLG" in exp["summary_markdown"]
    assert exp["summary_json"]["version"] == "9.0.0"


def test_v9_11_unknown_scenario_raises_clean_value_error() -> None:
    try:
        _run_preset("NON_EXISTENT_SCENARIO")
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "Unknown scenario_id" in str(exc)


def test_v9_12_galla_api_and_frontend_v9_components_wired() -> None:
    api = (REPO / "backend" / "app" / "galla_api.py").read_text(encoding="utf-8")
    assert 'version="9.0.0"' in api
    assert "/api/v1/v9/scenarios" in api
    assert "/api/v1/v9/scenario/simulate" in api
    assert "/api/v1/v9/readiness-export" in api
    for comp in ["ScenarioSimulatorBar.tsx", "ZeroDebtAndReminderCard.tsx", "JudgeInspectorDrawer.tsx", "SoundboxMunimCard.tsx"]:
        assert (REPO / "frontend" / "src" / "components" / comp).exists()
    app_tsx = (REPO / "frontend" / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "JudgeInspectorDrawer" in app_tsx
    assert "ScenarioSimulatorBar" in app_tsx
    assert "ZeroDebtAndReminderCard" in app_tsx


def test_v9_13_zero_debug_statements_or_purple_or_em_dashes() -> None:
    for f in sorted(REPO.rglob("*")):
        if not f.is_file() or any(part in ("__pycache__", "tests", "scripts", "node_modules", "dist", ".venv", ".git", ".kilo") for part in f.parts):
            continue
        if f.suffix in (".py", ".ts", ".tsx", ".css", ".html", ".md", ".yaml", ".yml"):
            txt = f.read_text(encoding="utf-8", errors="ignore")
            assert "\u2014" not in txt, f"Em dash found in {f}"
            if f.suffix in (".ts", ".tsx", ".css", ".html"):
                assert "console.log" not in txt, f"console.log in {f}"
                assert "purple-" not in txt and "violet-" not in txt, f"Purple class in {f}"
                assert "speechSynthesis" not in txt, f"Auto-TTS in {f}"
            if f.suffix == ".py":
                ast.parse(txt, filename=str(f))


def test_v9_14_package_and_k8s_version_parity_9_0_0() -> None:
    assert '"version": "9.0.0"' in (REPO / "frontend" / "package.json").read_text(encoding="utf-8")
    assert ":9.0.0" in (REPO / "infra" / "k8s" / "deployment-service-hpa.yaml").read_text(encoding="utf-8")


def test_v9_15_observability_exempts_testclient_from_false_429() -> None:
    obs = (REPO / "backend" / "app" / "observability.py").read_text(encoding="utf-8")
    assert 'client_ip != "testclient"' in obs
    assert "GALLA_DISABLE_RATE_LIMIT" in obs


def test_v9_16_readiness_export_splits_day45_epd_and_day120_vintage_gates() -> None:
    res = _run_preset("NORMAL_CYCLE")
    exp = build_readiness_summary_export(res)
    md = exp["summary_markdown"]
    assert "Day-45 Pilot Gate" in md
    assert "7+ DPD Early Payment Default (EPD) < 2.0%" in md
    assert "Day-120 Vintage Scale Gate" in md
    assert "90+ DPD Expected Loss < 3.5%" in md
