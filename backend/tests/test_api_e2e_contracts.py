"""
8 End-to-End FastAPI Contract & Integration Tests via TestClient.
Verifies observability headers, Prometheus metrics, WhatsApp GSTIN validation,
X-Idempotency-Key replay & 409 conflict + signed PDF, adversarial drills,
compensating saga rollback, 16-thread optimistic CAS, and Meta HMAC webhooks.
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.galla_api import app

client = TestClient(app)


def test_e2e_01_health_and_ready_include_observability_and_security_headers() -> None:
    r_health = client.get("/api/v1/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "OK"
    assert r_health.headers.get("X-Request-ID", "").startswith("req_")
    assert float(r_health.headers["X-Process-Time-Ms"]) >= 0.0
    assert r_health.headers.get("X-Content-Type-Options") == "nosniff"
    assert r_health.headers.get("X-Frame-Options") == "DENY"

    r_ready = client.get("/api/v1/ready", headers={"X-Request-ID": "req_custom_probe01"})
    assert r_ready.status_code == 200
    body = r_ready.json()
    assert body["ready"] is True
    assert body["checks"]["forecaster_loaded"] is True
    assert body["checks"]["underwriter_loaded"] is True
    assert body["checks"]["sqlite_wal_integrity"] is True
    assert r_ready.headers.get("X-Request-ID") == "req_custom_probe01"
    assert r_ready.headers.get("X-Content-Type-Options") == "nosniff"


def test_e2e_02_prometheus_metrics_endpoint() -> None:
    client.get("/api/v1/health")
    res = client.get("/metrics")
    assert res.status_code == 200
    assert "text/plain" in res.headers.get("content-type", "")
    assert "galla_http_requests_total" in res.text
    assert "galla_http_request_latency_ms_avg" in res.text


def test_e2e_03_whatsapp_bill_valid_vs_tampered_gstin_eligibility() -> None:
    ok_res = client.post(
        "/api/v1/galla/analyze-whatsapp-bill",
        json={
            "merchant_id": "M0000",
            "opening_cash_inr": 55000.0,
            "message_text": "Bhai Sharma ji, MPD-2026-9012 ka Rs 1,62,000 2026-12-19 tak bhej dena, 4 din mein doge toh 2% cash discount milega, GSTIN 07AABCM4821K1ZH",
        },
    )
    assert ok_res.status_code == 200
    ok_inv = ok_res.json()["invoice"]
    assert ok_inv["gstin_validation"]["fully_valid"] is True
    assert ok_inv["direct_to_supplier_disbursal_eligible"] is True

    bad_res = client.post(
        "/api/v1/galla/analyze-whatsapp-bill",
        json={
            "merchant_id": "M0000",
            "opening_cash_inr": 55000.0,
            "message_text": "Bhai Sharma ji, MPD-2026-9099 ka Rs 1,62,000 2026-12-19 tak bhej dena, 2% discount, GSTIN 07AABCM4821K1Z0",
        },
    )
    assert bad_res.status_code == 200
    bad_inv = bad_res.json()["invoice"]
    assert bad_inv["gstin_validation"]["fully_valid"] is False
    assert bad_inv["direct_to_supplier_disbursal_eligible"] is False


def test_e2e_04_disburse_idempotency_replay_409_and_kfs_pdf() -> None:
    payload = {
        "merchant_id": "M0000",
        "lender_re_name": "Paytm Partner NBFC A",
        "supplier_name": "Metro Pharma Distributors",
        "supplier_gstin": "07AABCM4821K1ZH",
        "supplier_bank_beneficiary": "HDFC0000240-METRO",
        "invoice_no": "MPD-2026-E2E-01",
        "sanctioned_drawdown_inr": 60000.0,
        "tenor_days": 14,
        "interest_rate_pa_pct": 14.5,
        "processing_fee_inr": 150.0,
        "interest_cost_inr": 333.7,
        "total_credit_cost_inr": 483.7,
        "kfs_all_in_apr_pct": 21.02,
        "cooling_off_period_days": 3,
        "optimal_flex_sweep_pct": 8.0,
        "early_discount_savings_inr": 3240.0,
        "net_merchant_profit_inr": 2756.3,
    }
    idem_key = "e2e-disb-key-001"
    r1 = client.post("/api/v1/galla/disburse", json=payload, headers={"X-Idempotency-Key": idem_key})
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["idempotent_replay"] is False
    loan_id = d1["disbursal"]["loan_id"]

    r2 = client.post("/api/v1/galla/disburse", json=payload, headers={"X-Idempotency-Key": idem_key})
    assert r2.status_code == 200
    assert r2.json()["idempotent_replay"] is True
    assert r2.json()["disbursal"]["loan_id"] == loan_id

    mutated = {**payload, "sanctioned_drawdown_inr": 65000.0}
    r_conflict = client.post("/api/v1/galla/disburse", json=mutated, headers={"X-Idempotency-Key": idem_key})
    assert r_conflict.status_code == 409

    r_pdf = client.get(f"/api/v1/galla/kfs/{loan_id}.pdf")
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF")


def test_e2e_05_adversarial_drills_all_pass() -> None:
    res = client.post("/api/v1/galla/adversarial-drills")
    assert res.status_code == 200
    body = res.json()
    assert body["all_passed"] is True
    assert len(body["drills"]) == 5


def test_e2e_06_saga_execute_compensates_cleanly_on_step3_failure() -> None:
    res = client.post(
        "/api/v1/sys/saga/execute",
        json={
            "merchant_id": "M0000",
            "drawdown_inr": 45000.0,
            "supplier_gstin": "07AABCM4821K1ZH",
            "simulate_step3_bank_failure": True,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "SAGA_COMPENSATED_CLEAN_ROLLBACK"
    assert body["zero_balance_leak"] is True


def test_e2e_07_concurrency_race_drill_prevents_double_spend() -> None:
    res = client.post("/api/v1/sys/concurrency/race-drill?threads=16")
    assert res.status_code == 200
    body = res.json()
    assert body["double_spend_prevented"] is True
    assert body["winners"] == 1
    assert body["optimistic_lock_conflicts_409"] == 15


def test_e2e_08_meta_webhook_handshake_and_hmac_rejection() -> None:
    r_get = client.get(
        "/api/v1/webhooks/meta",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "paytm_galla_verify_2026",
            "hub.challenge": "challenge_token_9981",
        },
    )
    assert r_get.status_code == 200
    assert r_get.text == "challenge_token_9981"

    r_post = client.post(
        "/api/v1/webhooks/meta",
        content=b'{"merchant_id":"M0000","message_text":"hello"}',
        headers={"X-Hub-Signature-256": "sha256=forged_invalid_signature"},
    )
    assert r_post.status_code == 401
