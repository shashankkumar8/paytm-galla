"""
Paytm Galla Autopilot v8.0 Test Suite (14 Tests):
Verifies G7/G8 live gate wiring in ScopedTreasuryAutopilot, unified 8-stage pipeline,
dual-display AI Soundbox Hinglish/English cards, Paytm adaptation P&L math,
and zero stale v6.1 / v26.0 / backend_name regressions across the repo.
"""
from __future__ import annotations

import ast
import re
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.invoice_parser import compute_gstin_checksum_char, parse_whatsapp_hinglish_bill
from app.kfs_and_governance import FrozenDLGPortfolioTracker, GallaAuditMerkleLedger
from app.pipeline_orchestrator import (
    build_soundbox_dual_display_payload,
    run_treasury_pipeline,
    simulate_paytm_adaptation_pnl,
)
from app.treasury_autopilot import ScopedTreasuryAutopilot, analyze_counterparty_cadence, default_counterparty_streams

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent


class _StubForecaster:
    def forecast_14_days_and_cliff(self, history_df, opening_cash_inr, scheduled_invoices, demand_shock_pct=0.0):
        due_sum = sum(float(i.get("amount_inr", 0.0)) for i in scheduled_invoices)
        gap = max(0.0, due_sum - opening_cash_inr - 45000.0)
        return {
            "opening_cash_inr": opening_cash_inr,
            "cliff_detected": gap > 0,
            "cliff_date": "2026-12-19" if gap > 0 else None,
            "working_capital_gap_inr": round(gap, 2),
            "safe_to_spend_today_inr": 0.0 if gap > 0 else round(max(0.0, opening_cash_inr - due_sum), 2),
            "stacked_invoice_count": len(scheduled_invoices),
            "forecast_14d": [],
        }


class _StubUnderwriter:
    def generate_illustrative_lender_offer_scenarios(self, merchant, requested_drawdown_inr, tenor_days=14, early_discount_savings_inr=0.0, direct_to_supplier_gstin=""):
        cost = round(requested_drawdown_inr * 0.008, 2)
        return {
            "illustrative_lender_offer_scenarios": [{
                "lender_re_name": "Sample Partner RE C (Synthetic Offer)",
                "sanctioned_drawdown_inr": round(requested_drawdown_inr, 2),
                "tenor_days": tenor_days,
                "interest_rate_pa_pct": 14.0,
                "processing_fee_inr": 150.0,
                "interest_cost_inr": max(0.0, round(cost - 150.0, 2)),
                "total_credit_cost_inr": cost,
                "kfs_all_in_apr_pct": 21.0,
                "cooling_off_period_days": 3,
                "optimal_flex_sweep_pct": 8.0,
                "early_discount_savings_inr": round(early_discount_savings_inr, 2),
                "net_merchant_profit_inr": round(early_discount_savings_inr - cost, 2),
            }]
        }


def _make_sample_merchant(mid: str = "M0000", name: str = "Sharma Medicos (Pharmacy)") -> dict:
    return {"merchant_id": mid, "shop_name": name, "opening_cash": 55000.0, "weekday_floor_p10": 16000.0, "p2m_share": 0.78}


def _valid_bill(amount: float = 169176.0, disc_pct: float = 2.0, inv_no: str = "MPD-2026-8841") -> dict:
    prefix = "07AABCM4821K1Z"
    gstin = prefix + compute_gstin_checksum_char(prefix)
    return parse_whatsapp_hinglish_bill(
        f"Bill {inv_no} Rs {amount:,.0f} due 2026-12-19, {disc_pct}% cash discount, GSTIN {gstin}"
    )


def test_v8_01_eight_gate_autopilot_passes_closed_end_repeat_supplier() -> None:
    auto = ScopedTreasuryAutopilot(Ed25519PrivateKey.generate())
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "a.db")
        out = auto.evaluate_sandbox_decision(
            merchant_profile=_make_sample_merchant(),
            invoice=_valid_bill(),
            cliff_gap_inr=64000.0,
            underwriter=_StubUnderwriter(),
            portfolio_el_pct=2.23,
            ledger=led,
            dlg_tracker=FrozenDLGPortfolioTracker(),
            kfs_pdf_cache={},
            facility_type="CLOSED_END_INVOICE_DRAWDOWN",
            requested_dlg_cover_pct=4.5,
        )
        assert len(out["gates"]) == 8
        assert out["sandbox_decision_passed"] is True
        assert all(g["passed"] for g in out["gates"])


def test_v8_02_gate8_blocks_revolving_dlg_inside_live_engine() -> None:
    auto = ScopedTreasuryAutopilot(Ed25519PrivateKey.generate())
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "b.db")
        out = auto.evaluate_sandbox_decision(
            merchant_profile=_make_sample_merchant(),
            invoice=_valid_bill(),
            cliff_gap_inr=64000.0,
            underwriter=_StubUnderwriter(),
            portfolio_el_pct=2.23,
            ledger=led,
            dlg_tracker=FrozenDLGPortfolioTracker(),
            kfs_pdf_cache={},
            facility_type="REVOLVING_CREDIT_LINE",
            requested_dlg_cover_pct=5.0,
        )
        assert out["decision"] == "ABORTED_REVOLVING_DLG_PROHIBITED"
        assert out["financial_execution_performed"] is False


def test_v8_03_gate7_blocks_shell_supplier_with_zero_history() -> None:
    auto = ScopedTreasuryAutopilot(Ed25519PrivateKey.generate())
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "c.db")
        out = auto.evaluate_sandbox_decision(
            merchant_profile=_make_sample_merchant(),
            invoice=_valid_bill(),
            cliff_gap_inr=64000.0,
            underwriter=_StubUnderwriter(),
            portfolio_el_pct=2.23,
            ledger=led,
            dlg_tracker=FrozenDLGPortfolioTracker(),
            kfs_pdf_cache={},
            supplier_history={"observed_past_payouts": 0, "days_since_first_seen": 1, "historical_avg_invoice_inr": 0},
        )
        assert out["decision"] == "ABORTED_ANTI_COLLUSION_REVIEW"


def test_v8_04_gate7_blocks_4x_inflated_invoice_outlier() -> None:
    auto = ScopedTreasuryAutopilot(Ed25519PrivateKey.generate())
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "d.db")
        out = auto.evaluate_sandbox_decision(
            merchant_profile=_make_sample_merchant(),
            invoice=_valid_bill(amount=180000.0),
            cliff_gap_inr=64000.0,
            underwriter=_StubUnderwriter(),
            portfolio_el_pct=2.23,
            ledger=led,
            dlg_tracker=FrozenDLGPortfolioTracker(),
            kfs_pdf_cache={},
            supplier_history={"observed_past_payouts": 6, "days_since_first_seen": 90, "historical_avg_invoice_inr": 40000.0},
        )
        assert out["decision"] == "ABORTED_ANTI_COLLUSION_REVIEW"


def test_v8_05_unified_8_stage_pipeline_returns_waterfall_and_zero_llm() -> None:
    auto = ScopedTreasuryAutopilot(Ed25519PrivateKey.generate())
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "p.db")
        res = run_treasury_pipeline(
            merchant_profile=_make_sample_merchant(),
            history_df=None,
            forecaster=_StubForecaster(),
            underwriter=_StubUnderwriter(),
            autopilot=auto,
            ledger=led,
            dlg_tracker=FrozenDLGPortfolioTracker(),
            kfs_pdf_cache={},
            portfolio_el_pct=2.23,
            whatsapp_message_text="Bill MPD-2026-8841 Rs 1,69,176 due 2026-12-19, 2% cash discount, GSTIN 07AABCM4821K1ZH",
            language="hinglish",
        )
        assert res["pipeline_version"] == "9.0.0"
        assert res["llm_calls_used"] == 0
        assert res["real_funds_moved"] is False
        assert len(res["stages"]) == 8
        wf = res["liquidity_waterfall"]
        assert wf["borrowing_avoided_inr"] == 38000.0
        assert wf["residual_gap_after_recovery_inr"] < wf["gap_before_recovery_inr"]


def test_v8_06_pipeline_uses_sector_specific_overdue_buyers() -> None:
    m0 = analyze_counterparty_cadence(default_counterparty_streams("M0000"))["streams"][0]["counterparty"]
    m1 = analyze_counterparty_cadence(default_counterparty_streams("M0001"))["streams"][0]["counterparty"]
    m2 = analyze_counterparty_cadence(default_counterparty_streams("M0002"))["streams"][0]["counterparty"]
    assert "Clinic" in m0 and "IT Reseller" in m1 and "Restaurant" in m2


def test_v8_07_soundbox_dual_display_hinglish_and_english_switch() -> None:
    hi = build_soundbox_dual_display_payload(
        shop_name="Sharma Medicos (Pharmacy)", safe_to_spend_inr=0.0, opening_cash_inr=55000.0,
        overdue_buyer="City Clinic", overdue_amount_inr=38000.0, gap_after_recovery_inr=31176.0,
        net_discount_profit_inr=2700.0, recommended_action="RECOVER_OWN_CASH_FIRST", language="hinglish",
    )
    en = build_soundbox_dual_display_payload(
        shop_name="Sharma Medicos (Pharmacy)", safe_to_spend_inr=0.0, opening_cash_inr=55000.0,
        overdue_buyer="City Clinic", overdue_amount_inr=38000.0, gap_after_recovery_inr=31176.0,
        net_discount_profit_inr=2700.0, recommended_action="RECOVER_OWN_CASH_FIRST", language="english",
    )
    assert hi["auto_tts_disabled"] is True
    assert "asli Safe-to-Spend" in hi["voice_script_opt_in_only"]
    assert "Recover Rs.38,000" in en["voice_script_opt_in_only"]
    assert hi["front_screen"]["cash_illusion_gap_inr"] == 55000.0


def test_v8_08_paytm_adaptation_pnl_math_and_honesty_flag() -> None:
    out = simulate_paytm_adaptation_pnl(
        addressable_stores=1000000, adoption_pct=10.0, avg_monthly_invoice_draw_inr=100000.0,
        partner_dist_take_rate_pct=2.0, dlg_loss_reduction_bps=50,
    )
    assert out["not_official_paytm_guidance"] is True
    assert out["outputs"]["active_merchants"] == 100000
    assert out["outputs"]["annual_closed_end_invoice_throughput_cr"] == 12000.0
    assert out["outputs"]["illustrative_annual_fs_distribution_revenue_cr"] == 240.0
    assert out["outputs"]["illustrative_annual_dlg_loss_savings_cr"] == 60.0


def test_v8_09_galla_api_fixes_version_dialect_and_dynamic_sse() -> None:
    api = (REPO / "backend" / "app" / "galla_api.py").read_text(encoding="utf-8")
    assert 'version="9.0.0"' in api
    assert '"version": "9.0.0"' in api
    assert '"version": "6.1.0"' not in api
    assert "runtime_store.backend_name" not in api
    assert "runtime_store.dialect" in api
    assert 'meta_graph_api_version": "v26.0"' not in api
    assert "City Clinic B2B Buyer 5 Days Overdue" not in api


def test_v8_10_pipeline_mdr_defaults_to_deferred_zero_mdr() -> None:
    auto = ScopedTreasuryAutopilot(Ed25519PrivateKey.generate())
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "m.db")
        res = run_treasury_pipeline(
            merchant_profile=_make_sample_merchant(), history_df=None,
            forecaster=_StubForecaster(), underwriter=_StubUnderwriter(),
            autopilot=auto, ledger=led, dlg_tracker=FrozenDLGPortfolioTracker(),
            kfs_pdf_cache={}, portfolio_el_pct=2.23,
        )
        assert res["mdr_policy"]["policy_mode"] == "CURRENT_ZERO_MDR"
        assert res["mdr_policy"]["mdr_inr"] == 0.0


def test_v8_11_pipeline_no_debt_needed_for_healthy_merchant() -> None:
    auto = ScopedTreasuryAutopilot(Ed25519PrivateKey.generate())
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "h.db")
        prof = {**_make_sample_merchant(), "opening_cash": 250000.0}
        res = run_treasury_pipeline(
            merchant_profile=prof, history_df=None,
            forecaster=_StubForecaster(), underwriter=_StubUnderwriter(),
            autopilot=auto, ledger=led, dlg_tracker=FrozenDLGPortfolioTracker(),
            kfs_pdf_cache={}, portfolio_el_pct=2.23,
        )
        assert res["munim"]["recommended_action"] == "NO_DEBT_NEEDED_HOLD_STEADY"


def test_v8_12_frontend_components_wired_and_no_raw_v7_json_dump() -> None:
    assert (REPO / "frontend" / "src" / "components" / "SoundboxMunimCard.tsx").exists()
    assert (REPO / "frontend" / "src" / "components" / "PipelineRunnerCard.tsx").exists()
    app_tsx = (REPO / "frontend" / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "SoundboxMunimCard" in app_tsx and "PipelineRunnerCard" in app_tsx
    assert "Download KFS Preview PDF" in app_tsx
    v7p = (REPO / "frontend" / "src" / "components" / "V7GuardrailsPanel.tsx").read_text(encoding="utf-8")
    assert "JSON.stringify" not in v7p


def test_v8_13_repo_wide_version_and_meta_v27_consistency() -> None:
    assert '"version": "9.0.0"' in (REPO / "frontend" / "package.json").read_text(encoding="utf-8")
    assert "v26.0" not in (REPO / "docker-compose.yml").read_text(encoding="utf-8")
    assert "v27.0" in (REPO / "docker-compose.yml").read_text(encoding="utf-8")
    assert "v27.0" in (REPO / "infra" / "k8s" / "runtime-config.yaml").read_text(encoding="utf-8")


def test_v8_14_zero_em_dashes_and_clean_python_ast() -> None:
    for f in sorted(REPO.rglob("*")):
        if not f.is_file() or any(part in ("__pycache__", "node_modules", "dist", ".venv", ".git", ".kilo") for part in f.parts):
            continue
        if f.suffix in (".py", ".ts", ".tsx", ".md", ".css", ".html", ".yaml", ".yml"):
            txt = f.read_text(encoding="utf-8", errors="ignore")
            assert "\u2014" not in txt, f"Em dash found in {f}"
            if f.suffix == ".py":
                ast.parse(txt, filename=str(f))
