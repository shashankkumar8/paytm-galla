"""
Paytm Galla Autopilot v7.0 Apex Domain Guards, Observability & Paytm Contract Tests.
Covers RBI DLD 2025 Ch VI revolving DLG ban, 4-truth-domain reconciliation,
3-signal shell-GSTIN collusion shield, Paytm SplitSettlementInfo contract,
versioned NPCI UPI MDR (current deferred vs proposed 0.4%), Munim behavioral layer,
TokenBucket rate limiter, Prometheus metrics, and Meta Graph API v27.0 default.
"""
from __future__ import annotations

from app.observability import MetricsRegistry, TokenBucketRateLimiter
from app.paytm_core_guards import (
    build_munim_behavioral_nudge,
    build_paytm_split_instruction_contract,
    evaluate_four_truth_domains,
    evaluate_supplier_collusion_risk,
    evaluate_versioned_upi_mdr,
    validate_dlg_facility_structure,
)
from app.webhooks_qstash_meta import META_GRAPH_API_VERSION


def test_v7_01_revolving_credit_dlg_strictly_prohibited() -> None:
    blocked = validate_dlg_facility_structure(facility_type="REVOLVING_CREDIT_LINE", requested_dlg_cover_pct=5.0)
    assert blocked["compliant"] is False
    assert blocked["decision"] == "BLOCKED_REGULATORY_VIOLATION"
    assert any("REVOLVING" in v or "revolving" in v.lower() for v in blocked["violations"])

    allowed_zero = validate_dlg_facility_structure(facility_type="REVOLVING_CREDIT_LINE", requested_dlg_cover_pct=0.0)
    assert allowed_zero["compliant"] is True


def test_v7_02_closed_end_invoice_dlg_cap_and_slas() -> None:
    ok = validate_dlg_facility_structure(facility_type="CLOSED_END_INVOICE_DRAWDOWN", requested_dlg_cover_pct=4.5, tenor_days=14)
    assert ok["compliant"] is True
    over = validate_dlg_facility_structure(facility_type="CLOSED_END_INVOICE_DRAWDOWN", requested_dlg_cover_pct=6.0, tenor_days=14)
    assert over["compliant"] is False
    late_sla = validate_dlg_facility_structure(facility_type="CLOSED_END_INVOICE_DRAWDOWN", requested_dlg_cover_pct=3.0, invocation_sla_days=180)
    assert late_sla["compliant"] is False


def test_v7_03_four_truth_domains_separate_soundbox_and_settlement() -> None:
    res = evaluate_four_truth_domains(
        [
            {"txn_ref": "T1", "amount_inr": 10000, "payment_status": "SUCCESS", "soundbox_ack_received": False, "settlement_status": "SETTLED_UTR", "utr": "UTR123"},
            {"txn_ref": "T2", "amount_inr": 6000, "payment_status": "SUCCESS", "soundbox_ack_received": True, "settlement_status": "BATCH_PENDING", "utr": ""},
            {"txn_ref": "T3", "amount_inr": 2000, "payment_status": "FAILED", "soundbox_ack_received": True, "settlement_status": "NOT_SETTLED", "utr": ""},
        ],
        settled_opening_bank_cash_inr=50000.0,
    )
    td = res["truth_domains"]
    assert td["payment_truth_success_inr"] == 16000.0
    assert td["device_soundbox_silent_on_success"] == 1
    assert td["device_unverified_audio_mismatches"] == 1
    assert res["spendable_treasury_cash_inr"] == 60000.0
    assert res["unsettled_excluded_from_credit_basis_inr"] == 6000.0


def test_v7_04_anti_collusion_blocks_shell_gstin_outlier_and_duplicate() -> None:
    shell = evaluate_supplier_collusion_risk(
        supplier_gstin="07AABCM4821K1ZH", invoice_no="S1", invoice_amount_inr=160000,
        observed_past_payouts=0, days_since_first_seen=2, historical_avg_invoice_inr=0,
    )
    assert shell["autopay_allowed"] is False
    assert shell["decision"] == "HUMAN_KYB_REVIEW_REQUIRED"

    outlier = evaluate_supplier_collusion_risk(
        supplier_gstin="07AABCM4821K1ZH", invoice_no="S2", invoice_amount_inr=600000,
        observed_past_payouts=5, days_since_first_seen=60, historical_avg_invoice_inr=150000,
    )
    assert outlier["autopay_allowed"] is False
    assert any("OUTLIER" in f for f in outlier["flags"])

    good = evaluate_supplier_collusion_risk(
        supplier_gstin="07AABCM4821K1ZH", invoice_no="S3", invoice_amount_inr=168000,
        observed_past_payouts=5, days_since_first_seen=60, historical_avg_invoice_inr=160000,
    )
    assert good["autopay_allowed"] is True
    assert good["decision"] == "VERIFIED_FOR_SCOPED_AUTOPAY"

    dup = evaluate_supplier_collusion_risk(
        supplier_gstin="07AABCM4821K1ZH", invoice_no="S3", invoice_amount_inr=168000,
        observed_past_payouts=5, days_since_first_seen=60, historical_avg_invoice_inr=160000,
        seen_duplicate_fingerprints={good["fingerprint_sha256"]},
    )
    assert dup["decision"] == "HARD_BLOCK"


def test_v7_05_paytm_split_instruction_contract_and_refund_schema() -> None:
    c = build_paytm_split_instruction_contract(
        parent_mid="P1", order_id="O1", vendor_child_mid="V1",
        gross_order_inr=10000.0, vendor_share_pct=85.0, fee_percentage_from_vendor=2.0, refund_amount_inr=1000.0,
    )
    assert c["lsp_pool_passthrough"] is False
    assert c["initiate_transaction_split"]["splitType"] == "POST_TXN"
    assert c["initiate_transaction_split"]["splitSettlementInfo"]["splitInfo"][0]["amount"]["value"] == "8500.00"
    assert "split_refund_payload" in c


def test_v7_06_versioned_npci_upi_mdr_deferred_vs_proposed() -> None:
    cur = evaluate_versioned_upi_mdr(ticket_inr=5000.0, policy_mode="CURRENT_ZERO_MDR")
    assert cur["mdr_inr"] == 0.0
    prop = evaluate_versioned_upi_mdr(ticket_inr=5000.0, policy_mode="PROPOSED_SEP2026_0_4_PCT")
    assert prop["mdr_inr"] == 20.0
    cap = evaluate_versioned_upi_mdr(ticket_inr=100000.0, policy_mode="PROPOSED_SEP2026_0_4_PCT")
    assert cap["mdr_inr"] == 300.0
    fuel = evaluate_versioned_upi_mdr(ticket_inr=5000.0, policy_mode="PROPOSED_SEP2026_0_4_PCT", mcc="5541")
    assert fuel["mdr_inr"] == 5.0
    exempt = evaluate_versioned_upi_mdr(ticket_inr=5000.0, policy_mode="PROPOSED_SEP2026_0_4_PCT", is_p2pm_exempt=True)
    assert exempt["mdr_inr"] == 0.0


def test_v7_07_munim_behavioral_zero_debt_first_and_alert_fatigue() -> None:
    rec = build_munim_behavioral_nudge(
        shop_name="Sharma Medicos (Pharmacy)", bank_balance_inr=55000.0,
        upcoming_7d_obligations_inr=169000.0, overdue_buyer_recoverable_inr=38000.0,
        safe_to_spend_p10_inr=0.0, alerts_sent_today=2,
    )
    assert rec["recommended_action"] == "RECOVER_OWN_CASH_FIRST"
    assert rec["illusion_warning"] is True

    quiet = build_munim_behavioral_nudge(
        shop_name="Sharma Medicos", bank_balance_inr=120000.0,
        upcoming_7d_obligations_inr=20000.0, overdue_buyer_recoverable_inr=0.0,
        safe_to_spend_p10_inr=90000.0, alerts_sent_today=3, daily_alert_budget=2,
    )
    assert quiet["recommended_action"] == "NO_DEBT_NEEDED_HOLD_STEADY"
    assert quiet["suppress_push_alert_fatigue"] is True


def test_v7_08_token_bucket_rate_limiter_throttles_burst() -> None:
    lim = TokenBucketRateLimiter(rate_per_sec=1.0, burst=2.0)
    assert lim.allow("1.2.3.4")[0] is True
    assert lim.allow("1.2.3.4")[0] is True
    ok, retry = lim.allow("1.2.3.4")
    assert ok is False and retry > 0.0


def test_v7_09_prometheus_metrics_registry_counts_429() -> None:
    reg = MetricsRegistry()
    reg.record("/api/v1/health", 200, 1.5)
    reg.record("/api/v1/v7/dlg-facility-check", 429, 0.2)
    text = reg.render_prometheus_text()
    assert "galla_http_requests_total 2" in text
    assert "galla_http_rate_limited_total 1" in text


def test_v7_10_meta_graph_api_version_updated_to_v27() -> None:
    assert META_GRAPH_API_VERSION == "v27.0"
