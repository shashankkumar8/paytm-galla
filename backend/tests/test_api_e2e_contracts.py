"""
10 End-to-End FastAPI Contract Tests for Paytm Galla Autopilot v5.0.
Verifies observability headers, Prometheus /metrics, /api/v1/ready, WhatsApp Mod-36 gating,
idempotency 409 + signed KFS PDF, 5 adversarial drills, Autopilot execute-cycle,
Saga rollback, 16-thread race drill, DB N+1 benchmark, and Meta/QStash HMAC webhooks.
"""
from __future__ import annotations

import json

from fastapi.testclient import TestClient

from app.galla_api import META_APP_SECRET, META_VERIFY_TOKEN, QSTASH_SIGNING_SECRET, app
from app.webhooks_qstash_meta import build_qstash_publish_headers, sign_hmac_sha256

client = TestClient(app)


def test_e2e_01_health_ready_and_security_headers() -> None:
    r_h = client.get("/api/v1/health")
    assert r_h.status_code == 200
    assert r_h.json()["status"] == "OK"
    assert r_h.headers.get("X-Request-ID", "").startswith("req_")
    assert float(r_h.headers["X-Process-Time-Ms"]) >= 0.0
    assert r_h.headers.get("X-Content-Type-Options") == "nosniff"
    assert r_h.headers.get("X-Frame-Options") == "DENY"

    r_r = client.get("/api/v1/ready", headers={"X-Request-ID": "req_custom_probe01"})
    assert r_r.status_code == 200
    body = r_r.json()
    assert body["ready"] is True
    assert body["checks"]["forecaster_loaded"] is True
    assert body["checks"]["underwriter_loaded"] is True
    assert body["checks"]["sqlite_wal_integrity"] is True
    assert r_r.headers.get("X-Request-ID") == "req_custom_probe01"


def test_e2e_02_prometheus_metrics_exposition() -> None:
    client.get("/api/v1/health")
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "text/plain" in r.headers.get("content-type", "")
    assert "galla_http_requests_total" in r.text
    assert "galla_http_request_latency_ms_avg" in r.text


def test_e2e_03_whatsapp_hinglish_valid_vs_tampered_gstin() -> None:
    client.post("/api/v1/galla/reset")
    ok = client.post(
        "/api/v1/galla/analyze-whatsapp-bill",
        json={
            "merchant_id": "M0000",
            "opening_cash_inr": 55000.0,
            "message_text": "Bhai MPD-2026-7711 Rs 1,62,000 2026-12-19, 2% discount, GSTIN 07AABCM4821K1ZH",
        },
    )
    assert ok.status_code == 200
    assert ok.json()["invoice"]["direct_to_supplier_disbursal_eligible"] is True

    bad = client.post(
        "/api/v1/galla/analyze-whatsapp-bill",
        json={
            "merchant_id": "M0000",
            "opening_cash_inr": 55000.0,
            "message_text": "Bhai MPD-2026-7712 Rs 1,62,000 2026-12-19, 2% discount, GSTIN 07AABCM4821K1Z0",
        },
    )
    assert bad.status_code == 200
    assert bad.json()["invoice"]["direct_to_supplier_disbursal_eligible"] is False


def test_e2e_04_disbursal_idempotency_409_and_binary_kfs_pdf() -> None:
    client.post("/api/v1/galla/reset")
    payload = {
        "merchant_id": "M0000",
        "lender_re_name": "HDFC Bank MSME Line (RE)",
        "supplier_name": "Metro Pharma Distributors",
        "supplier_gstin": "07AABCM4821K1ZH",
        "supplier_bank_beneficiary": "HDFC0000240 / 50200088419201",
        "invoice_no": "MPD-2026-8841",
        "sanctioned_drawdown_inr": 64000.0,
        "tenor_days": 14,
        "interest_rate_pa_pct": 14.2,
        "processing_fee_inr": 224.0,
        "interest_cost_inr": 348.5,
        "total_credit_cost_inr": 572.5,
        "kfs_all_in_apr_pct": 23.3,
        "cooling_off_period_days": 3,
        "optimal_flex_sweep_pct": 8.0,
        "early_discount_savings_inr": 3383.52,
        "net_merchant_profit_inr": 2811.02,
    }
    r1 = client.post("/api/v1/galla/disburse", json=payload, headers={"X-Idempotency-Key": "e2e-idem-1"})
    assert r1.status_code == 200 and r1.json()["idempotent_replay"] is False
    loan_id = r1.json()["disbursal"]["loan_id"]

    r2 = client.post("/api/v1/galla/disburse", json=payload, headers={"X-Idempotency-Key": "e2e-idem-1"})
    assert r2.status_code == 200 and r2.json()["idempotent_replay"] is True
    assert r2.json()["disbursal"]["loan_id"] == loan_id

    mutated = dict(payload, sanctioned_drawdown_inr=75000.0)
    r3 = client.post("/api/v1/galla/disburse", json=mutated, headers={"X-Idempotency-Key": "e2e-idem-1"})
    assert r3.status_code == 409

    pdf_resp = client.get(f"/api/v1/galla/kfs/{loan_id}.pdf")
    assert pdf_resp.status_code == 200 and pdf_resp.content.startswith(b"%PDF")


def test_e2e_05_five_live_adversarial_drills_pass() -> None:
    r = client.post("/api/v1/galla/adversarial-drills")
    assert r.status_code == 200
    body = r.json()
    assert body["all_passed"] is True
    assert body["passed_count"] == 5


def test_e2e_06_autopilot_execute_cycle_disburses_and_aborts_traps() -> None:
    client.post("/api/v1/galla/reset")
    r = client.post("/api/v1/galla/autopilot/execute-cycle?merchant_id=M0000")
    assert r.status_code == 200
    evs = r.json()["autonomous_events"]
    assert evs[0]["executed_autonomously"] is True
    assert evs[1]["decision"] == "ABORTED_DUPLICATE_FINANCING"
    assert evs[2]["executed_autonomously"] is False


def test_e2e_07_saga_step3_bank_timeout_compensates_cleanly() -> None:
    r = client.post(
        "/api/v1/sys/saga/execute",
        json={
            "merchant_id": "M0000",
            "drawdown_inr": 45000.0,
            "supplier_gstin": "07AABCM4821K1ZH",
            "simulate_step3_bank_failure": True,
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "SAGA_COMPENSATED_CLEAN_ROLLBACK"
    assert body["zero_balance_leak"] is True


def test_e2e_08_16_thread_race_drill_prevents_double_spend() -> None:
    r = client.post("/api/v1/sys/concurrency/race-drill?threads=16")
    assert r.status_code == 200
    body = r.json()
    assert body["winners"] == 1
    assert body["optimistic_lock_conflicts_409"] == 15
    assert body["double_spend_prevented"] is True


def test_e2e_09_db_n_plus_one_benchmark_uses_composite_index() -> None:
    r = client.get("/api/v1/sys/db/n-plus-one-benchmark")
    assert r.status_code == 200
    body = r.json()
    assert body["naive_n_plus_one"]["sql_queries_executed"] == 51
    assert body["optimized_indexed_batch"]["sql_queries_executed"] == 1
    assert body["uses_composite_btree_index"] is True


def test_e2e_10_meta_and_qstash_hmac_webhooks_verify_and_reject_tampering() -> None:
    r_get = client.get(
        f"/api/v1/webhooks/meta?hub.mode=subscribe&hub.verify_token={META_VERIFY_TOKEN}&hub.challenge=CHAL2026"
    )
    assert r_get.status_code == 200 and r_get.text == "CHAL2026"

    raw = json.dumps(
        {"message_text": "Bill Rs 50,000 due 2026-12-19, 2% discount, GSTIN 07AABCM4821K1ZH"}
    ).encode("utf-8")
    good_sig = "sha256=" + sign_hmac_sha256(META_APP_SECRET, raw)
    assert client.post("/api/v1/webhooks/meta", content=raw, headers={"X-Hub-Signature-256": good_sig}).status_code == 200
    assert client.post("/api/v1/webhooks/meta", content=raw, headers={"X-Hub-Signature-256": "sha256=deadbeef"}).status_code == 401

    q_hdrs = build_qstash_publish_headers(signing_secret=QSTASH_SIGNING_SECRET, raw_body=raw, retries=3)
    assert client.post("/api/v1/webhooks/qstash/dispatch", content=raw, headers=q_hdrs).status_code == 200
    assert (
        client.post(
            "/api/v1/webhooks/qstash/dispatch",
            content=raw,
            headers={**q_hdrs, "Upstash-Signature": "forged"},
        ).status_code
        == 401
    )
