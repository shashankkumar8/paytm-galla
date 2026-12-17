"""
12 On-Ground Merchant Hygiene, Section 58 Tax Shield & Hold/Lien Tests (v9.0.0).
Covers mixed personal/business UPI commingling (arXiv:2508.05425 & 2510.16066),
false GST panic prevention, Income Tax Act 2025 Section 58 (6% vs 8%, Rs.3Cr vs Rs.2Cr,
bearer-cheque trap, 4% early warning), aggregator hold / cyber-cell lien liquidity exclusion,
and counterfeit Soundbox audio spoofing detection.
"""
from __future__ import annotations

from pathlib import Path

from app.galla_ground_truth import (
    classify_commingled_upi_ledger,
    evaluate_hold_lien_and_audio_guard,
    evaluate_section58_digital_shield,
    sample_commingled_transactions,
)

REPO = Path(__file__).resolve().parents[2]


def test_gt_01_commingled_ledger_strips_family_self_and_refund_noise() -> None:
    res = classify_commingled_upi_ledger(sample_commingled_transactions("M0000"), business_type="GOODS")
    assert res["raw_total_upi_credits_inr"] > 40_00_000.0
    assert res["clean_underwriting_revenue_inr"] == 31_30_000.0
    assert res["non_turnover_commingled_noise_inr"] == 12_50_000.0
    assert res["false_gst_panic_prevented"] is True
    assert res["underwriting_over_lending_prevented"] is True


def test_gt_02_exempt_only_vendor_does_not_trigger_gst_registration() -> None:
    txs = [{"txn_id": "1", "amount_inr": 45_00_000.0, "description": "Fresh milk and vegetables retail counter"}]
    res = classify_commingled_upi_ledger(txs, business_type="GOODS")
    assert res["exempt_essential_sales_inr"] == 45_00_000.0
    assert res["clean_exceeds_gst_threshold"] is False


def test_gt_03_services_threshold_is_20_lakh() -> None:
    txs = [{"txn_id": "1", "amount_inr": 25_00_000.0, "description": "Clinic consultation and lab services"}]
    res = classify_commingled_upi_ledger(txs, business_type="SERVICES")
    assert res["gst_registration_threshold_inr"] == 20_00_000.0
    assert res["clean_exceeds_gst_threshold"] is True


def test_gt_04_frozen_hold_excluded_from_clean_sales_and_tracked() -> None:
    txs = [{"txn_id": "1", "amount_inr": 36000.0, "description": "RuPay CC sale", "under_hold_or_lien": True}]
    res = classify_commingled_upi_ledger(txs)
    assert res["frozen_hold_or_lien_inr"] == 36000.0
    assert res["clean_underwriting_revenue_inr"] == 0.0


def test_gt_05_section58_optimal_95pct_digital_unlocks_3cr_and_6pct() -> None:
    res = evaluate_section58_digital_shield(annual_digital_receipts_inr=24_200_000.0, annual_cash_receipts_inr=800_000.0)
    assert res["qualifies_for_3cr_ceiling"] is True
    assert res["applicable_turnover_ceiling_inr"] == 30_000_000.0
    assert res["status"] == "OPTIMAL_6PCT_3CR_ELIGIBLE"
    assert res["estimated_annual_tax_saved_inr"] > 90000.0


def test_gt_06_section58_early_warning_between_4_and_5_pct_cash() -> None:
    res = evaluate_section58_digital_shield(annual_digital_receipts_inr=9_550_000.0, annual_cash_receipts_inr=450_000.0)
    assert res["qualifies_for_3cr_ceiling"] is True
    assert res["status"] == "EARLY_WARNING_NEAR_5PCT_CLIFF"


def test_gt_07_section58_bearer_cheque_pushes_cash_over_5pct_dropping_limit_to_2cr() -> None:
    res = evaluate_section58_digital_shield(
        annual_digital_receipts_inr=23_800_000.0,
        annual_cash_receipts_inr=600_000.0,
        annual_bearer_cheque_inr=800_000.0,
    )
    assert res["qualifies_for_3cr_ceiling"] is False
    assert res["applicable_turnover_ceiling_inr"] == 20_000_000.0
    assert res["within_presumptive_ceiling"] is False
    assert res["status"] == "CEILING_DROPPED_TO_2CR"


def test_gt_08_hold_and_cyber_lien_subtracted_from_spendable_cash() -> None:
    res = evaluate_hold_lien_and_audio_guard(
        settled_bank_cash_inr=55000.0,
        aggregator_review_hold_inr=18000.0,
        cyber_cell_lien_inr=12000.0,
        soundbox_audio_played=False,
        switch_utr_confirmed=True,
    )
    assert res["total_encumbered_inr"] == 30000.0
    assert res["truly_spendable_cash_inr"] == 25000.0
    assert res["counterfeit_soundbox_audio_suspected"] is False
    assert len(res["release_pack_72h_checklist"]) >= 5


def test_gt_09_counterfeit_soundbox_audio_detected_when_no_switch_utr() -> None:
    res = evaluate_hold_lien_and_audio_guard(
        settled_bank_cash_inr=55000.0,
        soundbox_audio_played=True,
        switch_utr_confirmed=False,
    )
    assert res["counterfeit_soundbox_audio_suspected"] is True
    assert any("counterfeit" in item["purpose"].lower() for item in res["release_pack_72h_checklist"])


def test_gt_10_api_routes_wired_for_ground_truth_endpoints() -> None:
    api = (REPO / "backend" / "app" / "galla_api.py").read_text(encoding="utf-8")
    assert "/api/v1/v9/ground-truth/hygiene-audit" in api
    assert "/api/v1/v9/ground-truth/section58-tracker" in api
    assert "/api/v1/v9/ground-truth/hold-lien-pack" in api


def test_gt_11_frontend_on_ground_shield_panel_wired_without_cluttering_overview() -> None:
    assert (REPO / "frontend" / "src" / "components" / "OnGroundShieldPanel.tsx").exists()
    app_tsx = (REPO / "frontend" / "src" / "App.tsx").read_text(encoding="utf-8")
    assert "OnGroundShieldPanel" in app_tsx


def test_gt_12_ground_truth_module_has_zero_em_dashes() -> None:
    for p in [
        REPO / "backend" / "app" / "galla_ground_truth.py",
        REPO / "frontend" / "src" / "components" / "OnGroundShieldPanel.tsx",
    ]:
        assert "\u2014" not in p.read_text(encoding="utf-8")


def test_gt_13_u3_classifies_as_personal_family_and_retail_items_not_false_positives() -> None:
    res = classify_commingled_upi_ledger(sample_commingled_transactions("M0000"), business_type="GOODS")
    assert res["buckets"]["PERSONAL_FAMILY_TRANSFER"] == 620000.0
    assert res["buckets"]["LOAN_OR_REFUND_NON_TURNOVER"] == 240000.0
    # Legitimate retail items containing "birthday", "gift", "brother", "family" must remain TAXABLE_BUSINESS_SALE
    retail = classify_commingled_upi_ledger([
        {"txn_id": "R1", "amount_inr": 1200.0, "description": "Birthday cake and gift hamper sale"},
        {"txn_id": "R2", "amount_inr": 4500.0, "description": "Brother printer toner cartridge and family pack atta"},
        {"txn_id": "R3", "amount_inr": 300.0, "description": "Fresh paneer counter sale"},
    ])
    assert retail["taxable_business_sales_inr"] == 5700.0
    assert retail["exempt_essential_sales_inr"] == 300.0
    assert retail["non_turnover_commingled_noise_inr"] == 0.0


def test_gt_14_pa_hold_counts_in_gst_supply_but_excluded_from_credit_underwriting() -> None:
    res = classify_commingled_upi_ledger(sample_commingled_transactions("M0000"), business_type="GOODS")
    assert res["clean_underwriting_revenue_inr"] == 31_30_000.0
    assert res["gst_supply_turnover_inr"] == 31_66_000.0
    u6 = next(r for r in res["rows"] if r["txn_id"].endswith("U6"))
    assert u6["counts_for_gst_turnover"] is True
    assert u6["counts_for_underwriting"] is False


def test_gt_15_section58_flags_above_3cr_and_zero_receipts_accurately() -> None:
    over = evaluate_section58_digital_shield(annual_digital_receipts_inr=34_650_000.0, annual_cash_receipts_inr=350_000.0)
    assert over["within_presumptive_ceiling"] is False
    assert over["status"] == "EXCEEDS_3CR_PRESUMPTIVE_CEILING"

    empty = evaluate_section58_digital_shield(annual_digital_receipts_inr=0.0, annual_cash_receipts_inr=0.0)
    assert empty["status"] == "NO_RECEIPTS_RECORDED"
    assert empty["qualifies_for_3cr_ceiling"] is False


def test_gt_16_hold_lien_shortfall_and_typed_api_schema_verified() -> None:
    over_lien = evaluate_hold_lien_and_audio_guard(
        settled_bank_cash_inr=20000.0,
        aggregator_review_hold_inr=18000.0,
        cyber_cell_lien_inr=15000.0,
    )
    assert over_lien["truly_spendable_cash_inr"] == 0.0
    assert over_lien["encumbrance_exceeds_balance"] is True
    assert over_lien["lien_shortfall_inr"] == 13000.0

    api = (REPO / "backend" / "app" / "galla_api.py").read_text(encoding="utf-8")
    assert "class CommingledTxnItem(BaseModel):" in api
    assert "max_length=500" in api


def test_gt_17_pipeline_deducts_stage0_encumbered_cash_from_opening_liquidity() -> None:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from app.kfs_and_governance import FrozenDLGPortfolioTracker, GallaAuditMerkleLedger
    from app.pipeline_orchestrator import run_treasury_pipeline
    from app.treasury_autopilot import ScopedTreasuryAutopilot
    import tempfile

    class _StubFC:
        def forecast_14_days_and_cliff(self, h, opening_cash_inr, scheduled_invoices, demand_shock_pct=0.0):
            return {"opening_cash_inr": opening_cash_inr, "cliff_detected": False, "cliff_date": None, "working_capital_gap_inr": 0.0, "safe_to_spend_today_inr": opening_cash_inr, "stacked_invoice_count": 0, "forecast_14d": []}

    with tempfile.TemporaryDirectory() as td:
        out = run_treasury_pipeline(
            merchant_profile={"merchant_id": "M0000", "shop_name": "Sharma Medicos", "opening_cash": 55000.0},
            history_df=None, forecaster=_StubFC(), underwriter=None,
            autopilot=ScopedTreasuryAutopilot(Ed25519PrivateKey.generate()),
            ledger=GallaAuditMerkleLedger(Path(td) / "enc.db"),
            dlg_tracker=FrozenDLGPortfolioTracker(), kfs_pdf_cache={}, portfolio_el_pct=2.04,
            opening_cash_inr=55000.0, encumbered_cash_inr=30000.0,
        )
        assert out["liquidity_waterfall"]["visible_bank_cash_inr"] == 55000.0
        assert out["liquidity_waterfall"]["encumbered_hold_or_lien_inr"] == 30000.0
        assert out["liquidity_waterfall"]["unencumbered_opening_cash_inr"] == 25000.0
        assert out["cashflow_cliff"]["safe_to_spend_today_inr"] == 25000.0
