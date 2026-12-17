"""
22 Real-World & Adversarial Automated Tests for Paytm Galla v3.0.
Covers official Mod-36 GSTIN checksum, SHA-256 duplicate blocking, custom CSV cold-start,
multi-invoice stacking, TCP 80% coverage, Calibrated GBDT ROC-AUC/KS/Brier/ECE,
Policy-aware sandbox scenarios, cooling-off exit preview, Ed25519 disclosure PDF, SQLite WAL concurrency
concurrency + Merkle tamper rejection, 500-req isolated benchmark (<15ms p95), and UI hygiene.
"""
from __future__ import annotations

import ast
import concurrent.futures
import tempfile
from pathlib import Path

import joblib
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.backtest_engine import run_isolated_underwriting_benchmark, run_macro_stress_test
from app.cashflow_forecaster import parse_uploaded_merchant_csv
from app.invoice_parser import InvoiceDeduplicator, compute_gstin_checksum_char, parse_gst_invoice_pdf, validate_gstin
from app.kfs_and_governance import (
    FrozenDLGPortfolioTracker,
    GallaAuditMerkleLedger,
    GallaDPDPConsentVault,
    render_signed_kfs_pdf,
    sign_ed25519,
    verify_ed25519,
    verify_merkle_proof,
)
from app.treasury_autopilot import default_counterparty_streams
from app.underwriting_optimizer import (
    calculate_cooling_off_exit_payoff,
    calculate_npci_2026_upi_mdr,
    compute_mdr_to_credit_arbitrage,
    simulate_flex_edi_slow_day_shield,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"
def _load_bundle_version_safe():
    import sklearn
    bpath = ROOT / "models" / "galla_v3_bundle.joblib"
    if bpath.exists():
        try:
            b = joblib.load(bpath)
            if b.get("bundle_schema_version") == 2 and b.get("runtime_versions", {}).get("scikit_learn") == sklearn.__version__:
                return b
        except Exception:
            pass
    from scripts.train_galla_models import train_and_save
    train_and_save()
    return joblib.load(bpath)


BUNDLE = _load_bundle_version_safe()
FORECASTER = BUNDLE["forecaster"]
UNDERWRITER = BUNDLE["underwriter"]
F_METRICS = BUNDLE["forecaster_metrics"]
U_METRICS = BUNDLE["underwriter_metrics"]
META_DF = BUNDLE["meta_df"]
HISTORIES = BUNDLE["demo_histories"]


def test_01_official_gstin_mod36_checksum_accepts_valid_and_rejects_tampered() -> None:
    inv = parse_gst_invoice_pdf((FIXTURES / "01_metro_pharma_gst_invoice.pdf").read_bytes())
    assert inv["gstin_validation"]["valid_mod36_checksum"] is True
    assert inv["gstin_validation"]["fully_valid"] is True
    # Flip last character of valid GSTIN -> Mod-36 checksum MUST fail!
    g = inv["supplier_gstin"]
    wrong_char = "0" if g[-1] != "0" else "1"
    tampered = validate_gstin(g[:14] + wrong_char)
    assert tampered["valid_mod36_checksum"] is False
    assert tampered["fully_valid"] is False


def test_02_real_gst_pdf_extraction_and_cash_discount() -> None:
    inv = parse_gst_invoice_pdf((FIXTURES / "01_metro_pharma_gst_invoice.pdf").read_bytes())
    assert inv["invoice_no"] == "MPD-2026-8841"
    assert inv["amount_inr"] == 169176.0
    assert inv["early_payment_discount_pct"] == 2.0
    assert inv["early_payment_savings_inr"] == 3383.52


def test_03_duplicate_gst_invoice_financing_blocked_by_sha256() -> None:
    dedup = InvoiceDeduplicator()
    raw = (FIXTURES / "03_bharat_kirana_wholesale_invoice.pdf").read_bytes()
    first = parse_gst_invoice_pdf(raw, deduplicator=dedup)
    second = parse_gst_invoice_pdf(raw, deduplicator=dedup)
    assert first["deduplication"]["duplicate_detected"] is False
    assert first["direct_to_supplier_disbursal_eligible"] is True
    assert second["deduplication"]["duplicate_detected"] is True
    assert second["direct_to_supplier_disbursal_eligible"] is False


def test_04_custom_uploaded_18day_csv_triggers_cold_start_conservatism() -> None:
    raw = (FIXTURES / "merchant_04_coldstart_18day_sample.csv").read_bytes()
    df, meta = parse_uploaded_merchant_csv(raw, shop_name="Fresh Chai & Bakery", segment="KIRANA_WHOLESALE", tenure_months=3)
    assert len(df) == 18
    assert meta["cold_start_mode"] is True
    scored = UNDERWRITER.score_merchant_with_attribution(meta)
    assert scored["cold_start_cap_applied"] is True
    cliff = FORECASTER.forecast_14_days_and_cliff(df, opening_cash_inr=30000.0, scheduled_invoices=[])
    assert cliff["cold_start_conservatism_applied"] is True


def test_05_multi_invoice_stacking_increases_working_capital_gap() -> None:
    inv1 = parse_gst_invoice_pdf((FIXTURES / "01_metro_pharma_gst_invoice.pdf").read_bytes())
    inv2 = parse_gst_invoice_pdf((FIXTURES / "03_bharat_kirana_wholesale_invoice.pdf").read_bytes())
    c1 = FORECASTER.forecast_14_days_and_cliff(HISTORIES["M0000"], opening_cash_inr=55000.0, scheduled_invoices=[inv1])
    c2 = FORECASTER.forecast_14_days_and_cliff(HISTORIES["M0000"], opening_cash_inr=55000.0, scheduled_invoices=[inv1, inv2])
    assert c2["stacked_invoice_count"] == 2
    assert c2["working_capital_gap_inr"] > c1["working_capital_gap_inr"]


def test_06_temporal_conformal_prediction_empirical_coverage_calibrated() -> None:
    assert 0.77 <= F_METRICS["tcp_calibrated_coverage"] <= 0.85
    assert F_METRICS["test_rows"] == 15000


def test_07_healthy_merchant_no_false_cliff() -> None:
    res = FORECASTER.forecast_14_days_and_cliff(HISTORIES["M0000"], opening_cash_inr=90000.0, scheduled_invoices=[])
    assert res["cliff_detected"] is False
    assert res["status_band"] == "GREEN_HEALTHY"
    assert res["safe_to_spend_today_inr"] == 90000.0


def test_08_calibrated_gbdt_underwriter_roc_auc_ks_brier_ece_and_synthetic_guardrail() -> None:
    assert U_METRICS["underwriting_roc_auc"] >= 0.84
    assert U_METRICS["ks_statistic"] >= 0.50
    assert U_METRICS["brier_score"] < 0.16
    assert U_METRICS["expected_calibration_error"] < 0.08
    assert U_METRICS["loss_guardrail_passed"] is True
    assert U_METRICS["regulatory_dlg_compliance_assessed"] is False
    assert U_METRICS["portfolio_expected_loss_pct"] < 5.0


def test_09_exact_additive_feature_attributions() -> None:
    scored = UNDERWRITER.score_merchant_with_attribution(META_DF.iloc[0].to_dict())
    assert scored["additivity_check_error"] < 1e-4
    assert len(scored["exact_feature_attributions"]) == 7


def test_10_synthetic_lender_offer_scenarios_sorted_by_apr() -> None:
    inv = parse_gst_invoice_pdf((FIXTURES / "01_metro_pharma_gst_invoice.pdf").read_bytes())
    healthy = META_DF.sort_values("true_pd").iloc[5].to_dict()
    out = UNDERWRITER.generate_illustrative_lender_offer_scenarios(
        healthy, requested_drawdown_inr=60000.0, tenor_days=14,
        early_discount_savings_inr=inv["early_payment_savings_inr"], direct_to_supplier_gstin=inv["supplier_gstin"],
    )
    offers = out["illustrative_lender_offer_scenarios"]
    assert len(offers) >= 2
    aprs = [o["kfs_all_in_apr_pct"] for o in offers]
    assert aprs == sorted(aprs)
    assert offers[0]["net_merchant_profit_inr"] > 1500.0
    assert offers[0]["lsp_pool_passthrough"] is False


def test_11_rbi_cooling_off_zero_penalty_exit_and_expiry_guard() -> None:
    ok = calculate_cooling_off_exit_payoff(60000.0, 14.0, days_held=1, cooling_off_days=3, processing_fee_retained_inr=210.0)
    assert ok["within_cooling_off"] is True
    assert ok["prepayment_penalty_inr"] == 0.0
    assert ok["proportionate_interest_inr"] < 30.0

    late = calculate_cooling_off_exit_payoff(60000.0, 14.0, days_held=5, cooling_off_days=3)
    assert late["within_cooling_off"] is False


def test_12_flex_edi_slow_day_shield_throttles_to_zero() -> None:
    sales = [24000, 26000, 22000, 3100, 25000, 29000, 2200, 27000]
    res = simulate_flex_edi_slow_day_shield(sales, weekday_floor_p10=16000.0, drawdown_plus_cost_inr=45000.0, flex_sweep_pct=8.0)
    assert res["flex_slow_days_shielded"] == 2
    assert res["schedule_preview"][3]["flex_sweep_deducted_inr"] == 0.0
    assert res["flex_zero_bounce_penalties"] is True


def test_13_npci_2026_upi_mdr_exact_rules_and_300_cap() -> None:
    assert calculate_npci_2026_upi_mdr(1800.0) == 0.0
    assert calculate_npci_2026_upi_mdr(5000.0, is_p2pm_exempt=True) == 0.0
    assert calculate_npci_2026_upi_mdr(5000.0) == 20.0
    assert calculate_npci_2026_upi_mdr(95000.0) == 300.0


def test_14_synthetic_mdr_counterfactual_is_labelled_non_causal() -> None:
    mid = META_DF[META_DF["segment"] == "ELECTRONICS_DEALER"].sort_values("true_pd").iloc[5].to_dict()
    arb = compute_mdr_to_credit_arbitrage(UNDERWRITER, mid, monthly_large_p2m_gmv_inr=350000.0)
    assert arb["pd_if_transparent_p2m"] < arb["pd_if_dodging_mdr"]
    assert arb["unlocked_credit_limit_delta_inr"] > 40000.0
    assert arb["net_monthly_merchant_gain_inr"] > 0.0
    assert arb["simulation_only"] is True
    assert arb["causal_claim"] is False


def test_15_macro_30pct_demand_shock_respects_synthetic_loss_guardrail() -> None:
    st = run_macro_stress_test(UNDERWRITER, META_DF, demand_shock_pct=-30.0, supplier_inflation_pct=15.0)
    assert st["loss_guardrail_passed"] is True
    assert st["regulatory_dlg_compliance_assessed"] is False
    assert st["optimized_expected_loss_pct"] < 5.0
    assert st["optimized_expected_loss_pct"] <= st["naive_static_el_pct"]


def test_16_sqlite_wal_24_thread_concurrency_and_merkle_tamper_rejection() -> None:
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "wal.db")

        def _w(i: int) -> int:
            return led.append("BURST", f"M{i:04d}", {"i": i})["event_id"]

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            ids = list(ex.map(_w, range(24)))
        assert len(set(ids)) == 24
        integ = led.verify_integrity()
        assert integ["valid"] is True and integ["total_events"] == 24

        proof = led.get_merkle_proof(ids[10])
        assert verify_merkle_proof(proof["leaf_hash"], proof["proof_path"], integ["merkle_root"]) is True
        bad = ("0" if proof["leaf_hash"][0] != "0" else "1") + proof["leaf_hash"][1:]
        assert verify_merkle_proof(bad, proof["proof_path"], integ["merkle_root"]) is False


def test_17_ed25519_signed_binary_rbi_kfs_pdf_generation() -> None:
    priv = Ed25519PrivateKey.generate()
    disb = {
        "loan_id": "GAL-TEST0001", "disbursed_utc": "2026-12-15T16:00:00+00:00",
        "lender_re_name": "Sample Partner RE C (Synthetic Offer)", "merchant_id": "M0000", "merchant_name": "Sharma Medicos",
        "supplier_name": "Metro Pharma Distributors", "supplier_gstin": "07AABCM4821K1ZH",
        "supplier_bank_beneficiary": "SAMPLE-BANK-CODE / DEMO-ACCOUNT-0001", "sanctioned_drawdown_inr": 64800.0,
        "tenor_days": 14, "optimal_flex_sweep_pct": 8.5, "interest_rate_pa_pct": 14.1,
        "processing_fee_inr": 226.8, "interest_cost_inr": 350.4, "kfs_all_in_apr_pct": 23.2,
        "early_discount_savings_inr": 3383.52, "net_merchant_profit_inr": 2806.32, "cooling_off_period_days": 3,
    }
    signed = sign_ed25519(disb, priv)
    assert verify_ed25519(signed) is True
    pdf = render_signed_kfs_pdf(disb, signed, "a" * 64)
    assert pdf.startswith(b"%PDF") and len(pdf) > 3500


def test_18_synthetic_portfolio_tracker_and_signed_scenario_preview() -> None:
    tracker = FrozenDLGPortfolioTracker()
    tracker.record_disbursal({"loan_id": "L1", "sanctioned_drawdown_inr": 100000.0, "status": "DISBURSED_DIRECT_TO_SUPPLIER"})
    snap = tracker.snapshot(portfolio_expected_loss_pct=3.41)
    assert snap["simulation_only"] is True
    assert snap["scenario_cover_minus_expected_loss_inr"] > 0.0
    assert "scenario_max_cover_assumption_5pct_inr" in snap
    assert snap["cims_dla_registered"] is False
    assert snap["live_re_portfolio_connected"] is False


def test_19_dpdp_consent_starts_denied_and_fixture_erasure_is_simulated() -> None:
    vault = GallaDPDPConsentVault()
    before = vault.snapshot()
    assert all(item["granted"] is False for item in before["consents"].values())
    assert before["data_localization_region"] == "NOT_CONFIGURED_LOCAL_DEMO"
    erased = vault.preview_optional_fixture_erasure()
    assert erased["storage_tiers"]["simulated_ephemeral_fixture_items"] == 0
    assert erased["operation_status"] == "SIMULATION_ONLY_NO_FILES_DELETED"
    assert erased["storage_tiers"]["statutory_records"] == "NO_STATUTORY_RECORDS_CREATED_BY_THIS_DEMO"


def test_20_isolated_500_request_benchmark_under_15ms_zero_pollution() -> None:
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "b.db")
        led.append("SEED", "M0000", {"ok": True})
        bm = run_isolated_underwriting_benchmark(UNDERWRITER, META_DF.iloc[0].to_dict(), led.count, total_requests=500)
        assert bm["isolation_proof"]["zero_state_pollution"] is True
        assert bm["p95_ms"] < 15.0


def test_21_all_3_pdfs_have_valid_mod36_gstin_and_4_csvs_present() -> None:
    for fn in ["01_metro_pharma_gst_invoice.pdf", "02_apex_electronics_gst_invoice.pdf", "03_bharat_kirana_wholesale_invoice.pdf"]:
        p = parse_gst_invoice_pdf((FIXTURES / fn).read_bytes())
        assert p["gstin_validation"]["fully_valid"] is True
    for csv_fn in ["merchant_01_sharma_medicos.csv", "merchant_02_bansal_electronics.csv", "merchant_03_gupta_kirana.csv", "merchant_04_coldstart_18day_sample.csv"]:
        assert (FIXTURES / csv_fn).exists()


def test_22_code_and_frontend_production_hygiene() -> None:
    repo = ROOT.parent
    for pyf in (repo / "backend" / "app").glob("*.py"):
        txt = pyf.read_text(encoding="utf-8")
        assert "\u2014" not in txt
        ast.parse(txt, filename=str(pyf))
    for fef in (repo / "frontend").rglob("*"):
        if any(part in ("node_modules", "dist") for part in fef.parts):
            continue
        if fef.is_file() and fef.suffix in (".ts", ".tsx", ".html", ".css"):
            txt = fef.read_text(encoding="utf-8")
            assert "\u2014" not in txt
            assert "fonts.googleapis.com" not in txt
            assert "speechSynthesis" not in txt
            assert "purple-" not in txt and "violet-" not in txt
            assert "Demo Mode" not in txt and "Demo Bar" not in txt


def test_23_whatsapp_hinglish_bill_parser_valid_and_tampered_gstin() -> None:
    from app.invoice_parser import parse_whatsapp_hinglish_bill

    msg = "Bhai Sharma ji, MPD-2026-9012 ka Rs 1,62,000 2026-12-19 tak bhej dena, 4 din mein doge toh 2% cash discount milega, GSTIN 07AABCM4821K1ZH"
    parsed = parse_whatsapp_hinglish_bill(msg)
    assert parsed["invoice_no"] == "MPD-2026-9012"
    assert parsed["amount_inr"] == 162000.0
    assert parsed["early_payment_discount_pct"] == 2.0
    assert parsed["early_payment_savings_inr"] == 3240.0
    assert parsed["gstin_validation"]["fully_valid"] is True
    assert parsed["direct_to_supplier_disbursal_eligible"] is True

    tampered = parse_whatsapp_hinglish_bill(msg.replace("07AABCM4821K1ZH", "07AABCM4821K1Z0"))
    assert tampered["gstin_validation"]["valid_mod36_checksum"] is False
    assert tampered["direct_to_supplier_disbursal_eligible"] is False


def test_24_live_5_adversarial_fault_injection_drills_all_pass() -> None:
    from app.backtest_engine import run_5_adversarial_drills

    res = run_5_adversarial_drills(FORECASTER, UNDERWRITER, META_DF, FIXTURES)
    assert res["all_passed"] is True
    assert res["passed_count"] == 5
    assert res["total_drills"] == 5


def test_25_soundbox_morning_brief_generation() -> None:
    from app.backtest_engine import build_soundbox_morning_brief

    b_ok = build_soundbox_morning_brief("Sharma Medicos (Pharmacy)", 42000.0, False)
    assert "Safe-to-Spend" in b_ok["hinglish_brief"]
    b_cliff = build_soundbox_morning_brief("Sharma Medicos", 0.0, True, 64884.0, "2026-12-19", 3383.52)
    assert "64,884" in b_cliff["hinglish_brief"]


def test_26_powershell_launchers_and_zero_em_dash_final_check() -> None:
    repo = ROOT.parent
    assert (repo / "start_backend.ps1").exists()
    assert (repo / "start_frontend.ps1").exists()
    for pyf in (repo / "backend" / "app").glob("*.py"):
        assert "\u2014" not in pyf.read_text(encoding="utf-8")


def test_27_cadence_detects_missing_b2b_buyer_inflow_and_upcoming_obligations() -> None:
    from app.treasury_autopilot import analyze_counterparty_cadence, default_counterparty_streams

    res = analyze_counterparty_cadence(default_counterparty_streams("M0000"), current_day_index=180)
    assert res["streams_monitored"] == 3
    assert res["missing_expected_inflow_risk_inr"] > 20000.0
    assert res["predicted_7d_recurring_obligations_inr"] > 100000.0
    statuses = {s["status"] for s in res["streams"]}
    assert "MISSING_EXPECTED_INFLOW" in statuses
    assert "UPCOMING_RECURRING_OBLIGATION" in statuses


def test_28_autopilot_executes_valid_positive_arbitrage_and_mints_signed_kfs_pdf() -> None:
    from app.treasury_autopilot import ScopedTreasuryAutopilot

    priv = Ed25519PrivateKey.generate()
    auto = ScopedTreasuryAutopilot(priv)
    dedup = InvoiceDeduplicator()
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "auto.db")
        dlg = FrozenDLGPortfolioTracker()
        kfs_cache: dict[str, bytes] = {}
        prof = {**META_DF.sort_values("true_pd").iloc[5].to_dict(), "shop_name": "Sharma Medicos"}
        inv = parse_gst_invoice_pdf((FIXTURES / "01_metro_pharma_gst_invoice.pdf").read_bytes(), deduplicator=dedup)
        out = auto.evaluate_sandbox_decision(
            merchant_profile=prof, invoice=inv, cliff_gap_inr=62000.0,
            underwriter=UNDERWRITER, portfolio_el_pct=2.23, ledger=led, dlg_tracker=dlg, kfs_pdf_cache=kfs_cache,
        )
        assert out["executed_autonomously"] is False
        assert out["decision"] == "SANDBOX_PAYMENT_INSTRUCTION_PREPARED"
        assert out["real_funds_moved"] is False
        assert out["disbursal"]["execution_environment"] == "SANDBOX_ONLY"
        assert out["loan_id"] in kfs_cache and kfs_cache[out["loan_id"]].startswith(b"%PDF")


def test_29_autopilot_autonomously_aborts_duplicate_replay_and_tampered_gstin() -> None:
    from app.invoice_parser import parse_whatsapp_hinglish_bill
    from app.treasury_autopilot import ScopedTreasuryAutopilot

    priv = Ed25519PrivateKey.generate()
    auto = ScopedTreasuryAutopilot(priv)
    dedup = InvoiceDeduplicator()
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "auto_abort.db")
        dlg = FrozenDLGPortfolioTracker()
        kfs_cache: dict[str, bytes] = {}
        prof = {**META_DF.sort_values("true_pd").iloc[5].to_dict(), "shop_name": "Sharma Medicos"}

        raw = (FIXTURES / "01_metro_pharma_gst_invoice.pdf").read_bytes()
        _ = parse_gst_invoice_pdf(raw, deduplicator=dedup)
        inv_dup = parse_gst_invoice_pdf(raw, deduplicator=dedup)
        ab_dup = auto.evaluate_sandbox_decision(
            merchant_profile=prof, invoice=inv_dup, cliff_gap_inr=60000.0,
            underwriter=UNDERWRITER, portfolio_el_pct=2.23, ledger=led, dlg_tracker=dlg, kfs_pdf_cache=kfs_cache,
        )
        assert ab_dup["executed_autonomously"] is False
        assert ab_dup["decision"] == "ABORTED_DUPLICATE_FINANCING"

        inv_bad = parse_whatsapp_hinglish_bill("Bill Rs 80,000 due 2026-12-19, 2% discount, GSTIN 07AABCM4821K1Z0", deduplicator=dedup)
        ab_bad = auto.evaluate_sandbox_decision(
            merchant_profile=prof, invoice=inv_bad, cliff_gap_inr=50000.0,
            underwriter=UNDERWRITER, portfolio_el_pct=2.23, ledger=led, dlg_tracker=dlg, kfs_pdf_cache=kfs_cache,
        )
        assert ab_bad["executed_autonomously"] is False
        assert ab_bad["decision"] in ("ABORTED_UNALLOWLISTED_COUNTERPARTY", "ABORTED_INVALID_MOD36_GSTIN")


def test_30_autopilot_aborts_negative_arbitrage_and_synthetic_loss_guardrail_breach() -> None:
    from app.invoice_parser import parse_whatsapp_hinglish_bill
    from app.treasury_autopilot import ScopedTreasuryAutopilot

    priv = Ed25519PrivateKey.generate()
    auto = ScopedTreasuryAutopilot(priv)
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "auto_arb.db")
        dlg = FrozenDLGPortfolioTracker()
        kfs_cache: dict[str, bytes] = {}
        prof = {**META_DF.sort_values("true_pd").iloc[5].to_dict(), "shop_name": "Sharma Medicos"}

        # Valid allowlisted GSTIN, but 0.1% discount -> negative arbitrage -> MUST ABORT!
        inv_low = parse_whatsapp_hinglish_bill("Bill MPD-2026-9911 Rs 90,000 due 2026-12-19, 0.1% cash discount, GSTIN 07AABCM4821K1ZH")
        ab_low = auto.evaluate_sandbox_decision(
            merchant_profile=prof, invoice=inv_low, cliff_gap_inr=50000.0,
            underwriter=UNDERWRITER, portfolio_el_pct=2.23, ledger=led, dlg_tracker=dlg, kfs_pdf_cache=kfs_cache,
        )
        assert ab_low["executed_autonomously"] is False
        assert ab_low["decision"] == "ABORTED_NEGATIVE_OR_LOW_ARBITRAGE"

        # High synthetic portfolio EL (4.8% >= 4.5% application guardrail) -> MUST ABORT!
        inv_good = parse_gst_invoice_pdf((FIXTURES / "01_metro_pharma_gst_invoice.pdf").read_bytes())
        ab_dlg = auto.evaluate_sandbox_decision(
            merchant_profile=prof, invoice=inv_good, cliff_gap_inr=50000.0,
            underwriter=UNDERWRITER, portfolio_el_pct=4.8, ledger=led, dlg_tracker=dlg, kfs_pdf_cache=kfs_cache,
        )
        assert ab_dlg["executed_autonomously"] is False
        assert ab_dlg["decision"] == "ABORTED_SYNTHETIC_LOSS_GUARDRAIL"


def test_31_autopilot_frontend_and_backend_zero_em_dash_hygiene() -> None:
    repo = ROOT.parent
    assert (repo / "frontend" / "src" / "components" / "AutopilotDaemonPanel.tsx").exists()
    for f in list((repo / "backend" / "app").glob("*.py")) + list((repo / "frontend" / "src").rglob("*.ts*")):
        txt = f.read_text(encoding="utf-8")
        assert "\u2014" not in txt


def test_32_paytm_split_settlement_normal_vs_monsoon_slow_day_shield() -> None:
    from app.split_settlement_engine import route_paytm_split_settlement

    # Normal-day scenario: sample allocation computes Rs.2,000 to the modelled lender route and Rs.23,000 to the merchant route
    norm = route_paytm_split_settlement(
        daily_customer_inflow_inr=25000.0, weekday_floor_p10_inr=16000.0, active_loan_outstanding_inr=64000.0, flex_sweep_pct=8.0, partner_bank="HDFC"
    )
    assert norm["ppbl_dependency"] is None
    assert norm["simulation_only"] is True
    assert norm["live_paytm_rail_connected"] is False
    assert norm["slow_day_shield_triggered"] is False
    assert norm["splits"][1]["amount_inr"] == 2000.0
    assert norm["splits"][0]["amount_inr"] == 23000.0

    # Slow-day scenario: below 45% of the sample P10 floor, the modelled sweep is zero.
    slow = route_paytm_split_settlement(
        daily_customer_inflow_inr=3200.0, weekday_floor_p10_inr=16000.0, active_loan_outstanding_inr=64000.0, flex_sweep_pct=8.0, partner_bank="AXIS"
    )
    assert slow["slow_day_shield_triggered"] is True
    assert slow["splits"][1]["amount_inr"] == 0.0
    assert slow["splits"][0]["amount_inr"] == 3200.0
    assert slow["bounce_penalty_inr"] == 0.0


def test_33_npci_credit_line_purpose_tagging_approves_wholesale_and_blocks_gaming() -> None:
    from app.split_settlement_engine import validate_npci_credit_line_purpose

    ok = validate_npci_credit_line_purpose("5122", supplier_gstin_valid=True)
    assert ok["purpose_tag_compliant"] is True
    bad = validate_npci_credit_line_purpose("7995", supplier_gstin_valid=True)
    assert bad["purpose_tag_compliant"] is False
    assert bad["rejection_reason"] is not None


def test_34_collect_before_credit_shrinks_loan_gap_at_zero_interest() -> None:
    from app.split_settlement_engine import build_collect_before_credit_action

    res = build_collect_before_credit_action(
        merchant_vpa="m0000.store@pthdfc", merchant_name="Sharma Medicos",
        overdue_counterparty="City Clinic", overdue_amount_inr=38000.0, days_overdue=5, working_capital_gap_inr=64884.0,
    )
    assert res["gap_after_recovery_inr"] == 26884.0
    assert res["estimated_borrowing_cost_saved_inr"] > 300.0
    assert res["upi_payment_uri_preview"].startswith("upi://pay?pa=m0000.store@pthdfc")
    assert res["payment_link_status"] == "URI_PREVIEW_NOT_VERIFIED_OR_SENT"


def test_35_uli_origination_packet_is_a_document_package_not_live_connectivity() -> None:
    from app.split_settlement_engine import build_uli_origination_packet

    prof = META_DF.iloc[0].to_dict()
    uw = UNDERWRITER.score_merchant_with_attribution(prof)
    inv = parse_gst_invoice_pdf((FIXTURES / "01_metro_pharma_gst_invoice.pdf").read_bytes())
    pkt = build_uli_origination_packet(merchant=prof, invoice=inv, underwriting=uw, drawdown_inr=60000.0)
    assert pkt["live_rbi_uli_call"] is False
    assert pkt["integration_status"] == "NOT_CONNECTED"
    assert pkt["submission_mode"] == "DOCUMENT_PACKAGE_ONLY"
    assert "live_uli_lenders_available" not in pkt
    assert pkt["beneficiary_gstin"] == inv["supplier_gstin"]
    assert pkt["data_services_invoked"] == []
    assert pkt["planned_data_sources_subject_to_partner_access"]


def test_36_interactive_mandate_update_flips_autopilot_live() -> None:
    from app.treasury_autopilot import ScopedTreasuryAutopilot

    priv = Ed25519PrivateKey.generate()
    auto = ScopedTreasuryAutopilot(priv)
    # Raise min_net_arbitrage_profit_inr to Rs.5,000 -> Metro Pharma (~Rs.2.3k profit) MUST ABORT live!
    auto.update_mandate(min_net_arbitrage_profit_inr=5000.0)
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "flip.db")
        dlg = FrozenDLGPortfolioTracker()
        kfs_cache: dict[str, bytes] = {}
        prof = {**META_DF.sort_values("true_pd").iloc[5].to_dict(), "shop_name": "Sharma Medicos"}
        inv = parse_gst_invoice_pdf((FIXTURES / "01_metro_pharma_gst_invoice.pdf").read_bytes())
        out = auto.evaluate_sandbox_decision(
            merchant_profile=prof, invoice=inv, cliff_gap_inr=60000.0,
            underwriter=UNDERWRITER, portfolio_el_pct=2.23, ledger=led, dlg_tracker=dlg, kfs_pdf_cache=kfs_cache,
        )
        assert out["executed_autonomously"] is False
        assert out["decision"] == "ABORTED_NEGATIVE_OR_LOW_ARBITRAGE"


def test_37_prewarmed_500_req_benchmark_p99_under_15ms() -> None:
    with tempfile.TemporaryDirectory() as td:
        led = GallaAuditMerkleLedger(Path(td) / "b2.db")
        bm = run_isolated_underwriting_benchmark(UNDERWRITER, META_DF.iloc[0].to_dict(), led.count, total_requests=500)
        assert bm["p95_ms"] < 10.0
        assert bm["p99_ms"] < 15.0
        assert bm["isolation_proof"]["zero_state_pollution"] is True


def test_38_adoption_blueprint_and_full_repo_hygiene() -> None:
    repo = ROOT.parent
    assert (repo / "docs" / "PAYTM_ADOPTION_BLUEPRINT.md").exists()
    assert (repo / "frontend" / "src" / "components" / "SplitSettlementAndMdrPanel.tsx").exists()
    for f in list((repo / "backend" / "app").glob("*.py")) + list((repo / "frontend" / "src").rglob("*.ts*")):
        txt = f.read_text(encoding="utf-8")
        assert "\u2014" not in txt
        if f.suffix == ".py":
            ast.parse(txt, filename=str(f))


def test_39_ttl_lru_cache_hit_miss_eviction_and_invalidation() -> None:
    from app.resilience_and_messaging import TTLLRUCache

    c = TTLLRUCache(maxsize=2, default_ttl_sec=10.0)
    assert c.get("a") is None
    c.set("a", 1)
    c.set("b", 2)
    assert c.get("a") == 1  # promotes 'a', so 'b' is LRU
    c.set("c", 3)  # evicts 'b'
    assert c.get("b") is None
    assert c.stats()["evictions"] == 1
    c.invalidate("a")
    assert c.get("a") is None


def test_40_circuit_breaker_trips_open_and_short_circuits_fast() -> None:
    from app.resilience_and_messaging import CircuitBreaker, CircuitBreakerOpenError

    cb = CircuitBreaker("test-nbfc", failure_threshold=2, recovery_timeout_sec=5.0)
    for _ in range(2):
        try:
            cb.call(lambda: (_ for _ in ()).throw(ConnectionError("503")))
        except ConnectionError:
            pass
    assert cb.state == "OPEN"
    try:
        cb.call(lambda: "should_not_run")
        assert False, "Expected CircuitBreakerOpenError"
    except CircuitBreakerOpenError:
        assert cb.total_short_circuits == 1


def test_41_retry_exponential_backoff_succeeds_after_transient_failures() -> None:
    from app.resilience_and_messaging import execute_with_retry_backoff

    state = {"n": 0}

    def flaky() -> str:
        state["n"] += 1
        if state["n"] < 3:
            raise TimeoutError("transient timeout")
        return "SETTLED_OK"

    res = execute_with_retry_backoff(flaky, max_retries=3, base_delay_ms=5.0, timeout_sec=1.0)
    assert res["ok"] is True
    assert res["result"] == "SETTLED_OK"
    assert res["attempts"] == 3


def test_42_pubsub_event_bus_and_durable_queue_dlq_republish() -> None:
    from app.resilience_and_messaging import DurableMessageQueueWithDLQ, EventBus

    bus = EventBus()
    received: list[str] = []
    bus.subscribe("disbursal.saga", lambda e: received.append(e["payload"]["id"]))
    bus.publish("disbursal.saga", {"id": "S1"})
    assert received == ["S1"]

    q = DurableMessageQueueWithDLQ(max_retries=1)
    m = q.enqueue("cb", {"x": 1})
    q.drain_with_handler(lambda _: (_ for _ in ()).throw(RuntimeError("down")))
    assert q.snapshot()["dlq_depth"] == 1
    q.republish_from_dlq(m["message_id"])
    q.drain_with_handler(lambda _: "RECOVERED")
    assert q.snapshot()["dlq_depth"] == 0
    assert q.snapshot()["processed_count"] == 1


def test_43_16_thread_race_condition_optimistic_cas_prevents_double_spend() -> None:
    from app.saga_and_locks import CreditAccountConcurrencyStore

    with tempfile.TemporaryDirectory() as td:
        store = CreditAccountConcurrencyStore(Path(td) / "acc.db")
        res = store.run_race_condition_drill(threads=16, draw_amount_inr=80000.0)
        assert res["winners"] == 1
        assert res["optimistic_lock_conflicts_409"] == 15
        assert res["final_available_limit_inr"] == 20000.0
        assert res["double_spend_prevented"] is True


def test_44_distributed_lock_fencing_tokens_and_mutual_exclusion() -> None:
    from app.saga_and_locks import DistributedLockManager

    lm = DistributedLockManager()
    ok1, t1 = lm.acquire("disb:M0000", "node-A", ttl_sec=5.0)
    ok2, t2 = lm.acquire("disb:M0000", "node-B", ttl_sec=5.0)
    assert ok1 is True and t1 == 1
    assert ok2 is False and t2 == 0
    lm.release("disb:M0000", "node-A")
    ok3, t3 = lm.acquire("disb:M0000", "node-B", ttl_sec=5.0)
    assert ok3 is True and t3 > t1


def test_45_orchestrated_disbursal_saga_auto_compensates_on_bank_timeout() -> None:
    from app.saga_and_locks import CreditAccountConcurrencyStore, DisbursalSagaOrchestrator, DistributedLockManager

    with tempfile.TemporaryDirectory() as td:
        store = CreditAccountConcurrencyStore(Path(td) / "saga.db")
        orch = DisbursalSagaOrchestrator(store, DistributedLockManager())
        rb = orch.execute_saga(merchant_id="M0000", drawdown_inr=45000.0, supplier_gstin="07AABCM4821K1ZH", simulate_step3_bank_failure=True)
        assert rb["status"] == "SANDBOX_SAGA_COMPENSATED"
        assert rb["zero_balance_leak"] is True
        assert rb["balance_before_inr"] == rb["balance_after_inr"]
        assert rb["dlg_before_inr"] == rb["dlg_after_inr"]


def test_46_leader_election_prevents_split_brain_cron_execution() -> None:
    from app.saga_and_locks import DistributedLockManager, LeaderElectorAndCronScheduler

    lm = DistributedLockManager()
    node1 = LeaderElectorAndCronScheduler("galla-api-1", lm)
    node2 = LeaderElectorAndCronScheduler("galla-api-2", lm)
    assert node1.is_leader is True
    assert node2.is_leader is False
    r1 = node1.trigger_cron_job("CRON_MORNING_SOUNDBOX_BRIEF")
    r2 = node2.trigger_cron_job("CRON_MORNING_SOUNDBOX_BRIEF")
    assert r1["executed"] is True
    assert r2["executed"] is False


def test_47_db_indexing_n_plus_one_elimination_and_explain_plan() -> None:
    from app.db_architecture import IndexedQueryAndReplicaLab

    with tempfile.TemporaryDirectory() as td:
        lab = IndexedQueryAndReplicaLab(Path(td))
        try:
            repl = lab.write_primary_and_replicate("M0000", "2026-12-15", 22000.0)
            assert repl["written_to"] == "PRIMARY_CP_NODE"
            bench = lab.benchmark_n_plus_one_vs_indexed_batch()
            assert bench["exact_result_parity"] is True
            assert bench["naive_n_plus_one"]["sql_queries_executed"] == 51
            assert bench["optimized_indexed_batch"]["sql_queries_executed"] == 1
            assert bench["uses_composite_btree_index"] is True
        finally:
            lab.close()


def test_48_consistent_hash_shard_router_and_monthly_partitioning() -> None:
    from app.db_architecture import ConsistentHashShardRouter

    r = ConsistentHashShardRouter(num_shards=4)
    a = r.route_merchant("M0000", "2026-12-19")
    b = r.route_merchant("M0000", "2026-12-19")
    assert a == b
    assert a["range_partition"] == "merchant_settlements_p_2026_12"
    assert a["shard_id"].startswith("pg_shard_")


def test_49_meta_whatsapp_v26_template_and_hmac_webhook_verification(monkeypatch) -> None:
    from app.webhooks_qstash_meta import (
        build_meta_whatsapp_template_payload,
        dispatch_meta_whatsapp_template,
        sign_hmac_sha256,
        verify_meta_hub_signature,
    )

    payload = build_meta_whatsapp_template_payload(
        to_e164="+91 9876543210", template_name="paytm_galla_collect_before_credit",
        body_params=["City Clinic", "Rs.38,000", "5"], dynamic_url_suffix="pay/M0000",
    )
    assert payload["messaging_product"] == "whatsapp"
    assert payload["to"] == "919876543210"
    monkeypatch.delenv("META_WA_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("META_WA_PHONE_NUMBER_ID", raising=False)
    sent = dispatch_meta_whatsapp_template(payload)
    assert sent["mode"] == "DRY_RUN_NO_CREDENTIALS"
    assert sent["endpoint"] is None
    assert sent["real_message_sent"] is False

    raw = b'{"test":"ok"}'
    sig = "sha256=" + sign_hmac_sha256("sec", raw)
    assert verify_meta_hub_signature("sec", raw, sig) is True
    assert verify_meta_hub_signature("sec", raw + b"!", sig) is False


def test_50_upstash_qstash_jwt_signature_and_backoff_headers() -> None:
    from app.webhooks_qstash_meta import build_qstash_publish_headers, verify_qstash_signature

    raw = b'{"invoice":"MPD-2026-8841"}'
    hdrs = build_qstash_publish_headers(signing_secret="qsec", raw_body=raw, retries=3, schedule_id="sched_morning")
    assert hdrs["Upstash-Retries"] == "3"
    assert hdrs["Upstash-Retry-Delay"] == "pow(2, retried) * 1000"
    callback = "https://galla.example/api/v1/webhooks/qstash/dispatch"
    assert verify_qstash_signature("qsec", raw, hdrs["Upstash-Signature"], expected_url=callback) is True
    assert verify_qstash_signature("qsec", raw, hdrs["Upstash-Signature"], expected_url="https://attacker.example/hook") is False
    assert verify_qstash_signature("qsec", raw + b"x", hdrs["Upstash-Signature"], expected_url=callback) is False
    assert verify_qstash_signature("wrong-current", raw, hdrs["Upstash-Signature"], next_signing_secret="qsec", expected_url=callback) is True


def test_51_infra_manifests_docker_k8s_nginx_postgres_ci_present() -> None:
    repo = ROOT.parent
    expected = [
        repo / "docker-compose.yml",
        repo / "backend" / "Dockerfile",
        repo / "frontend" / "Dockerfile",
        repo / "infra" / "nginx" / "api_gateway.conf",
        repo / "infra" / "postgres" / "01_schema_partitioning_indexes.sql",
        repo / "infra" / "k8s" / "deployment-service-hpa.yaml",
        repo / ".github" / "workflows" / "ci.yml",
    ]
    for p in expected:
        assert p.exists() and p.stat().st_size > 150, f"Missing infra file: {p}"


def test_52_full_v5_codebase_ast_and_zero_em_dash_hygiene() -> None:
    repo = ROOT.parent
    for f in list((repo / "backend" / "app").glob("*.py")) + list((repo / "frontend" / "src").rglob("*.ts*")):
        txt = f.read_text(encoding="utf-8")
        assert "\u2014" not in txt, f"Em dash found in {f}"
        if f.suffix == ".py":
            ast.parse(txt, filename=str(f))



def test_53_runtime_store_persistent_idempotency_outbox_inbox_and_artifacts() -> None:
    from app.persistence import RuntimeStore

    with tempfile.TemporaryDirectory() as td:
        store = RuntimeStore(f"sqlite:///{Path(td) / 'runtime.db'}")
        claim = store.claim_idempotency("request-1", "hash-a")
        assert claim["status"] == "CLAIMED"
        store.complete_idempotency("request-1", {"status": "accepted", "amount": 100})
        replay = store.claim_idempotency("request-1", "hash-a")
        assert replay["status"] == "REPLAY" and replay["response"]["amount"] == 100
        assert store.claim_idempotency("request-1", "hash-b")["status"] == "CONFLICT"

        event = store.enqueue_outbox("invoice.created", {"invoice_id": "INV-1"}, message_id="evt-1")
        assert event["status"] == "QUEUED"
        claimed = store.claim_outbox(limit=1)
        assert claimed[0]["message_id"] == "evt-1"
        assert claimed[0]["payload"]["invoice_id"] == "INV-1"
        store.finish_outbox("evt-1")
        assert store.record_inbox("meta", "wamid.1", b'{"ok":true}') is True
        assert store.record_inbox("meta", "wamid.1", b'{"ok":true}') is False
        store.save_loan_artifact("LOAN-1", b"%PDF-preview", {"sha256": "abc"})
        assert store.get_loan_pdf("LOAN-1") == b"%PDF-preview"
        snap = store.snapshot()
        assert snap["persistent"] is True and snap["outbox_done"] == 1
        store.engine.dispose()


def test_54_outbox_reclaims_abandoned_processing_lease_and_routes_to_dlq() -> None:
    from sqlalchemy import text
    from app.persistence import RuntimeStore

    with tempfile.TemporaryDirectory() as td:
        store = RuntimeStore(f"sqlite:///{Path(td) / 'outbox.db'}")
        store.enqueue_outbox("retry.me", {"attempt": 1}, message_id="evt-retry")
        first = store.claim_outbox(limit=1, lease_seconds=5)[0]
        assert first["attempts"] == 1
        with store.engine.begin() as conn:
            conn.execute(text("UPDATE galla_outbox_messages SET updated_at=0 WHERE message_id='evt-retry'"))
        second = store.claim_outbox(limit=1, lease_seconds=5)[0]
        assert second["attempts"] == 2
        assert store.retry_outbox("evt-retry", "terminal provider failure", max_attempts=2) == "DEAD"
        assert store.snapshot()["outbox_dead"] == 1
        store.engine.dispose()


def test_55_meta_webhook_parser_reads_cloud_api_envelope_and_ignores_status_events() -> None:
    from app.webhooks_qstash_meta import extract_meta_whatsapp_messages

    body = {"entry": [{"changes": [{"value": {
        "contacts": [{"wa_id": "919876543210", "profile": {"name": "City Clinic"}}],
        "messages": [{"id": "wamid.abc", "from": "919876543210", "timestamp": "1797379200",
                      "type": "text", "text": {"body": "Invoice MPD-1 amount Rs 5000"}}],
        "statuses": [{"id": "wamid.old", "status": "delivered"}],
    }}]}]}
    messages = extract_meta_whatsapp_messages(body)
    assert len(messages) == 1
    assert messages[0]["provider_event_id"] == "wamid.abc"
    assert messages[0]["sender_name"] == "City Clinic"


def test_56_consistent_hash_ring_limits_remapping_when_shard_added() -> None:
    from app.db_architecture import ConsistentHashShardRouter

    old = ConsistentHashShardRouter(num_shards=4)
    new = ConsistentHashShardRouter(num_shards=5)
    merchants = [f"MERCHANT-{i:04d}" for i in range(500)]
    moved = sum(old.route_merchant(mid)["shard_id"] != new.route_merchant(mid)["shard_id"] for mid in merchants)
    assert 0 < moved < 170
    assert old.route_merchant("MERCHANT-1")["routing_algorithm"] == "SHA256_CONSISTENT_HASH_RING"


def test_57_persisted_whatsapp_consent_record_and_revocation(tmp_path):
    from app.persistence import RuntimeStore

    store = RuntimeStore(f"sqlite:///{tmp_path / 'consent.db'}")
    store.record_whatsapp_consent("+919876543210", "COLLECTION_REMINDER", "partner-ref-001", True, "TEST_PARTNER")
    assert store.has_whatsapp_consent("+919876543210", "COLLECTION_REMINDER", "partner-ref-001")
    assert not store.has_whatsapp_consent("+919876543210", "COLLECTION_REMINDER", "wrong-ref")
    store.record_whatsapp_consent("+919876543210", "COLLECTION_REMINDER", "partner-ref-001", False, "TEST_PARTNER")
    assert not store.has_whatsapp_consent("+919876543210", "COLLECTION_REMINDER", "partner-ref-001")


def test_58_sector_specific_counterparty_streams_are_not_pharmacy_only() -> None:
    pharmacy = default_counterparty_streams("M0000")
    electronics = default_counterparty_streams("M0001")
    kirana = default_counterparty_streams("M0002")
    assert "City Clinic" in pharmacy[0]["counterparty"]
    assert "IT Reseller" in electronics[0]["counterparty"]
    assert "Restaurant" in kirana[0]["counterparty"]
    assert "Bharat FMCG" in kirana[1]["counterparty"]
    assert len({pharmacy[0]["counterparty"], electronics[0]["counterparty"], kirana[0]["counterparty"]}) == 3
