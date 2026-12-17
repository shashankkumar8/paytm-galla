from __future__ import annotations

import pytest

from app.cashflow_product import apply_receivable_scenario, build_cashflow_plan
from app.cashflow_forecaster import parse_uploaded_merchant_csv
from app.partner_packet import render_partner_readiness_pdf
from app.persistence import RuntimeStore


def _forecast() -> dict:
    return {
        "opening_cash_inr": 20000.0,
        "minimum_cash_buffer_inr": 15000.0,
        "safe_to_spend_today_inr": 5000.0,
        "working_capital_gap_inr": 10000.0,
        "cliff_detected": True,
        "cliff_date": "2026-12-20",
        "minimum_p10_balance_inr": 5000.0,
        "status_band": "RED_CLIFF",
        "forecast_14d": [
            {
                "date": f"2026-12-{19 + i:02d}",
                "day_offset": i,
                "projected_p10_balance_inr": 20000.0 - (i * 1500.0),
                "projected_p50_balance_inr": 22000.0 - (i * 1200.0),
                "payable_due_inr": 1500.0,
            }
            for i in range(1, 15)
        ],
    }


def test_v8_receivable_scenario_never_mutates_baseline_and_applies_only_from_arrival_day() -> None:
    baseline = _forecast()
    original = [dict(row) for row in baseline["forecast_14d"]]
    result = apply_receivable_scenario(baseline, recovery_amount_inr=5000, recovery_day=4)
    assert result["assumption_only"] is True
    assert result["forecast_14d"][0]["scenario_recovery_inr"] == 0
    assert result["forecast_14d"][2]["scenario_recovery_inr"] == 0
    assert result["forecast_14d"][3]["scenario_recovery_inr"] == 5000
    assert baseline["forecast_14d"] == original
    assert result["disclaimer"].startswith("Hypothetical recovery only")


def test_v8_receivable_scenario_rejects_invalid_amount_and_day() -> None:
    with pytest.raises(ValueError):
        apply_receivable_scenario(_forecast(), recovery_amount_inr=-1, recovery_day=1)
    with pytest.raises(ValueError):
        apply_receivable_scenario(_forecast(), recovery_amount_inr=100, recovery_day=15)


def test_v8_build_plan_does_not_treat_overdue_recurrence_as_cash() -> None:
    cadence = {
        "source": "SYNTHETIC_DEMO_COUNTERPARTY_STREAMS",
        "streams": [{
            "direction": "INFLOW", "status": "MISSING_EXPECTED_INFLOW",
            "avg_amount_inr": 7000.0, "counterparty": "Sample Buyer",
            "days_overdue": 5, "p_absent_or_churn": 0.4,
        }],
    }
    plan = build_cashflow_plan(
        merchant={"merchant_id": "M-DEMO", "shop_name": "Demo Store", "history_days": 90},
        forecast=_forecast(), cadence=cadence,
    )
    assert plan["receivables"]["counted_as_cash_in_baseline"] is False
    assert plan["receivables"]["overdue_amount_ceiling_inr"] == 7000
    assert plan["baseline"]["working_capital_gap_inr"] == 10000
    assert plan["recovery_scenario"]["assumption_only"] is True
    assert "not verified" in plan["receivables"]["note"].lower()


def test_v8_custom_upload_without_receivable_ledger_does_not_create_synthetic_buyers() -> None:
    plan = build_cashflow_plan(
        merchant={"merchant_id": "CUSTOM_ABC123", "shop_name": "Uploaded Shop", "history_days": 14},
        forecast=_forecast(),
        cadence={"source": "NO_RECEIVABLE_LEDGER_UPLOADED", "streams": []},
    )
    assert plan["receivables"]["overdue_count"] == 0
    assert plan["receivables"]["overdue_amount_ceiling_inr"] == 0
    assert plan["receivables"]["source"] == "NO_RECEIVABLE_LEDGER_UPLOADED"
    assert "no buyer-ledger" in plan["receivables"]["note"].lower()
    assert plan["recommendation"]["code"] == "VERIFY_AND_PREPARE_PARTNER_REVIEW"


def test_v8_cashflow_action_store_is_idempotent_and_versioned(tmp_path) -> None:
    store = RuntimeStore(f"sqlite:///{tmp_path / 'actions.sqlite'}")
    payload = {"gap_inr": 12000, "source": "test"}
    first = store.create_cashflow_action(
        action_id="ACT-FIRST", merchant_id="M1", action_type="COLLECTION_FOLLOW_UP",
        title="Follow up buyer", description="Review ledger", payload=payload,
        idempotency_key="idem-key-0001",
    )
    replay = store.create_cashflow_action(
        action_id="ACT-SECOND", merchant_id="M1", action_type="COLLECTION_FOLLOW_UP",
        title="Follow up buyer", description="Review ledger", payload=payload,
        idempotency_key="idem-key-0001",
    )
    assert first["action_id"] == replay["action_id"] == "ACT-FIRST"
    assert replay["replayed"] is True

    with pytest.raises(ValueError):
        store.create_cashflow_action(
            action_id="ACT-THIRD", merchant_id="M1", action_type="COLLECTION_FOLLOW_UP",
            title="Different action", description="Changed payload", payload=payload,
            idempotency_key="idem-key-0001",
        )

    updated = store.transition_cashflow_action(
        action_id="ACT-FIRST", expected_version=1, expected_status="OPEN",
        new_status="IN_PROGRESS", actor="TEST", note="Picked up",
    )
    assert updated and updated["status"] == "IN_PROGRESS" and updated["version"] == 2
    stale = store.transition_cashflow_action(
        action_id="ACT-FIRST", expected_version=1, expected_status="OPEN",
        new_status="CANCELLED", actor="TEST", note="Stale write",
    )
    assert stale is None
    assert len(store.list_cashflow_action_events("ACT-FIRST")) == 2


def test_v8_pdf_partner_readiness_brief_is_real_pdf_and_has_safe_boundary() -> None:
    plan = {
        "merchant": {"merchant_id": "M-DEMO", "shop_name": "Demo Shop", "segment": "KIRANA", "city": "Noida"},
        "baseline": {"safe_to_spend_today_inr": 1000, "working_capital_gap_inr": 12000, "cliff_date": "2026-12-20", "minimum_p10_balance_inr": 3000},
        "recovery_scenario": {"scenario_gap_inr": 4000},
        "data_quality": {"training_data_provenance": "SYNTHETIC_DEMO_PANEL"},
        "receivables": {"overdue_amount_ceiling_inr": 8000, "note": "Synthetic recurrence only."},
        "upcoming_obligations": {"count": 1, "amount_inr": 10000},
        "inputs": {"source_mode": "SYNTHETIC_DEMO_MERCHANT", "opening_cash_inr": 20000, "opening_cash_provided": True, "minimum_cash_buffer_inr": 15000},
        "recommendation": {"title": "Review overdue buyer inflow"},
        "forecast_14d": [],
    }
    data = render_partner_readiness_pdf(plan)
    assert data.startswith(b"%PDF-")
    assert len(data) > 1200


def test_v8_csv_does_not_invent_opening_cash_and_rejects_missing_days() -> None:
    raw = b"txn_date,settlement_inr\n2026-12-01,1000\n2026-12-02,1100\n2026-12-03,900\n2026-12-04,1000\n2026-12-05,1200\n2026-12-06,800\n2026-12-07,950\n2026-12-08,1050\n"
    _, meta = parse_uploaded_merchant_csv(raw, shop_name="Test Shop")
    assert meta["opening_cash"] == 0.0
    assert meta["opening_cash_provided"] is False
    _, with_cash = parse_uploaded_merchant_csv(raw, shop_name="Test Shop", opening_cash_inr=42000)
    assert with_cash["opening_cash"] == 42000
    assert with_cash["opening_cash_provided"] is True
    _, zero_cash = parse_uploaded_merchant_csv(raw, shop_name="Zero Cash Shop", opening_cash_inr=0)
    assert zero_cash["opening_cash"] == 0
    assert zero_cash["opening_cash_provided"] is True
    incomplete = raw.replace(b"2026-12-04,1000\n", b"")
    with pytest.raises(ValueError, match="missing calendar dates"):
        parse_uploaded_merchant_csv(incomplete, shop_name="Test Shop")


def test_v8_missing_opening_cash_withholds_cash_gap_and_credit_recommendation() -> None:
    plan = build_cashflow_plan(
        merchant={
            "merchant_id": "CUSTOM_NO_CASH", "shop_name": "Uploaded Store",
            "history_days": 30, "opening_cash_provided": False,
        },
        forecast=_forecast(),
        cadence={"source": "NO_RECEIVABLE_LEDGER_UPLOADED", "streams": []},
    )
    assert plan["baseline"]["cash_position_ready"] is False
    assert plan["baseline"]["working_capital_gap_inr"] is None
    assert plan["baseline"]["safe_to_spend_today_inr"] is None
    assert plan["recommendation"]["code"] == "INPUT_REQUIRED"
    assert plan["recovery_scenario"]["available"] is False


def test_v8_receivable_csv_import_classifies_open_paid_and_disputed_rows() -> None:
    from datetime import date
    from app.receivable_ledger import parse_receivable_ledger_csv

    raw = (
        b"buyer_name,invoice_no,invoice_date,due_date,amount_inr,paid_amount_inr,status\n"
        b"City Clinic,INV-100,2026-11-01,2026-12-01,38000,10000,PART_PAID\n"
        b"Metro Buyer,INV-101,2026-12-01,2026-12-30,12000,0,OPEN\n"
        b"Disputed Buyer,INV-102,2026-11-01,2026-12-02,8000,0,DISPUTED\n"
        b"Paid Buyer,INV-103,2026-11-01,2026-12-02,5000,5000,PAID\n"
    )
    rows, summary = parse_receivable_ledger_csv(raw, today=date(2026, 12, 17))
    assert summary["rows_received"] == 4
    assert summary["overdue_invoice_count"] == 1
    assert summary["overdue_outstanding_inr"] == 28000
    assert rows[0]["verification_status"] == "MERCHANT_PROVIDED_UNVERIFIED"
    assert rows[0]["outstanding_inr"] == 28000
    assert rows[1]["is_overdue"] is False
    assert rows[2]["outstanding_inr"] == 0
    assert rows[3]["outstanding_inr"] == 0


def test_v8_receivable_csv_rejects_duplicates_and_invalid_paid_amount() -> None:
    from datetime import date
    from app.receivable_ledger import parse_receivable_ledger_csv

    duplicate = (
        b"buyer_name,invoice_no,due_date,amount_inr\n"
        b"Buyer A,INV-1,2026-12-01,1000\n"
        b"Buyer A,INV-1,2026-12-02,1000\n"
    )
    with pytest.raises(ValueError, match="duplicate"):
        parse_receivable_ledger_csv(duplicate, today=date(2026, 12, 17))

    invalid_paid = (
        b"buyer_name,invoice_no,due_date,amount_inr,paid_amount_inr\n"
        b"Buyer A,INV-1,2026-12-01,1000,1100\n"
    )
    with pytest.raises(ValueError, match="paid_amount"):
        parse_receivable_ledger_csv(invalid_paid, today=date(2026, 12, 17))


def test_v8_receivable_ledger_is_persisted_and_replaced_atomically(tmp_path) -> None:
    store = RuntimeStore(f"sqlite:///{tmp_path / 'receivables.sqlite'}")
    records = [{
        "buyer_name": "Buyer A", "invoice_no": "INV-1", "invoice_date": None,
        "due_date": "2026-12-01", "amount_inr": 1000.0, "paid_amount_inr": 200.0,
        "outstanding_inr": 800.0, "status": "PART_PAID", "is_overdue": True,
    }]
    store.replace_merchant_receivables("M1", records, "a" * 64)
    saved = store.list_merchant_receivables("M1")
    assert len(saved) == 1
    assert saved[0]["outstanding_inr"] == 800.0
    assert saved[0]["source"] == "MERCHANT_UPLOADED_RECEIVABLE_LEDGER"
    store.replace_merchant_receivables("M1", [], "b" * 64)
    assert store.list_merchant_receivables("M1") == []
