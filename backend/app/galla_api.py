"""Galla Autopilot v6 - evidence-first merchant treasury prototype.

The service provides synthetic cash-flow and underwriting scenarios, invoice parsing,
local Ed25519-signed mandate/disclosure previews, persistent idempotency and messaging
primitives, plus sandbox-only supplier-payment instructions. It is not a Paytm service,
regulated lender, payment processor or live disbursal endpoint.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import sklearn
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import os
from fastapi import FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import asyncio
from fastapi.responses import Response, StreamingResponse
from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field

from .backtest_engine import build_soundbox_morning_brief, run_5_adversarial_drills, run_isolated_underwriting_benchmark, run_macro_stress_test
from .cashflow_forecaster import (
    TemporalConformalCashflowForecaster,
    generate_merchant_panel,
    parse_uploaded_merchant_csv,
)
from .invoice_parser import InvoiceDeduplicator, parse_gst_invoice_pdf, parse_whatsapp_hinglish_bill
from .kfs_and_governance import (
    FrozenDLGPortfolioTracker,
    GallaAuditMerkleLedger,
    GallaDPDPConsentVault,
    render_signed_kfs_pdf,
    sign_ed25519,
)
from .split_settlement_engine import (
    build_collect_before_credit_action,
    build_uli_origination_packet,
    route_paytm_split_settlement,
    validate_npci_credit_line_purpose,
)
from .db_architecture import IndexedQueryAndReplicaLab
from .resilience_and_messaging import (
    CircuitBreaker,
    DurableMessageQueueWithDLQ,
    EventBus,
    TTLLRUCache,
    execute_with_retry_backoff,
)
from .saga_and_locks import (
    CreditAccountConcurrencyStore,
    DisbursalSagaOrchestrator,
    DistributedLockManager,
    LeaderElectorAndCronScheduler,
)
from .treasury_autopilot import ScopedTreasuryAutopilot, analyze_counterparty_cadence, default_counterparty_streams
from .webhooks_qstash_meta import (
    build_meta_whatsapp_template_payload,
    build_qstash_publish_headers,
    dispatch_meta_whatsapp_template,
    verify_meta_hub_signature,
    verify_qstash_signature,
    extract_meta_whatsapp_messages,
)
from .persistence import HybridCache, RuntimeStore
from .underwriting_optimizer import (
    CashFlowUnderwriter,
    calculate_cooling_off_exit_payoff,
    compute_mdr_to_credit_arbitrage,
    simulate_flex_edi_slow_day_shield,
)

APP_ENV = os.getenv("APP_ENV", "development").lower()
app = FastAPI(
    title="Paytm Galla Autopilot - Merchant Treasury & Working-Capital Platform",
    version="6.1.0",
    description="Evidence-first merchant treasury decisioning with a clearly isolated sandbox execution rail.",
)
ALLOWED_ORIGINS = [v.strip() for v in os.getenv(
    "CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080"
).split(",") if v.strip()]
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["Content-Type", "Authorization", "X-Idempotency-Key", "X-Hub-Signature-256", "Upstash-Signature"], allow_credentials=False)

BACKEND_ROOT = Path(__file__).resolve().parents[1]
LOCAL_STATE_DIR = Path(os.getenv("GALLA_STATE_DIR", str(BACKEND_ROOT / ".local")))
LOCAL_STATE_DIR.mkdir(parents=True, exist_ok=True)
FIXTURES_DIR = BACKEND_ROOT / "fixtures"
BUNDLE_PATH = BACKEND_ROOT / "models" / "galla_v3_bundle.joblib"
AUDIT_DB_PATH = LOCAL_STATE_DIR / "galla_audit.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{LOCAL_STATE_DIR / 'galla_runtime.db'}")
READ_REPLICA_URL = os.getenv("READ_REPLICA_URL")
runtime_store = RuntimeStore(DATABASE_URL, READ_REPLICA_URL, pool_size=int(os.getenv("DB_POOL_SIZE", "8")))
runtime_cache = HybridCache(os.getenv("REDIS_URL"), maxsize=1024, ttl_seconds=20)


def _load_signing_key() -> tuple[Ed25519PrivateKey, str]:
    """Load a stable local demo key or an injected PEM key; never package private material."""
    pem_text = os.getenv("GALLA_SIGNING_KEY_PEM", "").replace("\\n", "\n").strip()
    if pem_text:
        key = serialization.load_pem_private_key(pem_text.encode("utf-8"), password=None)
        if not isinstance(key, Ed25519PrivateKey):
            raise RuntimeError("GALLA_SIGNING_KEY_PEM must contain an Ed25519 private key")
        return key, "ENVIRONMENT_SECRET"
    if APP_ENV == "production":
        raise RuntimeError("Production requires GALLA_SIGNING_KEY_PEM from a secret manager/KMS mount")
    key_path = Path(os.getenv("GALLA_SIGNING_KEY_PATH", str(LOCAL_STATE_DIR / "ed25519_private_key.pem")))
    key_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        raw = key_path.read_bytes()
    except FileNotFoundError:
        key = Ed25519PrivateKey.generate()
        raw = key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        try:
            fd = os.open(str(key_path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(raw)
        except FileExistsError:
            raw = key_path.read_bytes()
        else:
            return key, "PERSISTED_LOCAL_DEMO_KEY"
    key = serialization.load_pem_private_key(raw, password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise RuntimeError("Stored Galla signing key is not Ed25519")
    return key, "PERSISTED_LOCAL_DEMO_KEY"


def _load_or_train_models() -> tuple[dict[str, Any], float]:
    t0 = time.perf_counter()
    if BUNDLE_PATH.exists():
        try:
            bundle = joblib.load(BUNDLE_PATH)
            versions = bundle.get("runtime_versions", {})
            if bundle.get("bundle_schema_version") == 2 and versions.get("scikit_learn") == sklearn.__version__:
                return bundle, round((time.perf_counter() - t0) * 1000.0, 1)
            print("Model artifact version mismatch; rebuilding from deterministic training pipeline.", flush=True)
        except Exception as exc:
            print(f"Model artifact could not be loaded ({type(exc).__name__}); rebuilding safely.", flush=True)
    panel_df, meta_df = generate_merchant_panel(n_merchants=600, n_days=180, seed=42)
    fc = TemporalConformalCashflowForecaster(alpha=0.20)
    fm = fc.fit_and_evaluate(panel_df)
    uw = CashFlowUnderwriter()
    um = uw.fit_and_evaluate(meta_df)
    bundle = {
        "forecaster": fc,
        "underwriter": uw,
        "forecaster_metrics": fm,
        "underwriter_metrics": um,
        "meta_df": meta_df,
        "demo_histories": {mid: panel_df[panel_df["merchant_id"] == mid].copy() for mid in ["M0000", "M0001", "M0002"]},
        "bundle_schema_version": 2,
        "runtime_versions": {"scikit_learn": sklearn.__version__, "joblib": joblib.__version__},
    }
    BUNDLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, BUNDLE_PATH, compress=3)
    return bundle, round((time.perf_counter() - t0) * 1000.0, 1)


_bundle, boot_load_ms = _load_or_train_models()
forecaster: TemporalConformalCashflowForecaster = _bundle["forecaster"]
underwriter: CashFlowUnderwriter = _bundle["underwriter"]
forecaster_metrics: dict[str, Any] = _bundle["forecaster_metrics"]
underwriter_metrics: dict[str, Any] = _bundle["underwriter_metrics"]
meta_df = _bundle["meta_df"]

# Runtime stores (thread-safe)
_state_lock = threading.Lock()
ledger = GallaAuditMerkleLedger(AUDIT_DB_PATH)
dlg_tracker = FrozenDLGPortfolioTracker()
dpdp_vault = GallaDPDPConsentVault()
deduplicator = InvoiceDeduplicator()
signing_key, signing_key_mode = _load_signing_key()
autopilot = ScopedTreasuryAutopilot(signing_key)

# Distributed Systems Runtime Layer (Cache, Circuit Breakers, EventBus, Queue/DLQ, Saga, Locks, Replicas, Leader/Cron)
NODE_ID = os.getenv("GALLA_NODE_ID", "galla-api-1")
META_APP_SECRET = os.getenv("META_APP_SECRET", "development-only-meta-secret-change-before-deploy")
META_VERIFY_TOKEN = os.getenv("META_VERIFY_TOKEN", "development-only-meta-verify-token")
QSTASH_CURRENT_SIGNING_KEY = os.getenv("QSTASH_CURRENT_SIGNING_KEY", "development-only-qstash-current-key")
QSTASH_NEXT_SIGNING_KEY = os.getenv("QSTASH_NEXT_SIGNING_KEY", "development-only-qstash-next-key")
QSTASH_CALLBACK_URL = os.getenv("QSTASH_CALLBACK_URL", "")
if APP_ENV == "production":
    required_secrets = [
        "META_APP_SECRET", "META_VERIFY_TOKEN", "QSTASH_CURRENT_SIGNING_KEY",
        "QSTASH_NEXT_SIGNING_KEY", "QSTASH_CALLBACK_URL",
        "GALLA_INTERNAL_API_TOKEN", "GALLA_CRON_TOKEN",
    ]
    missing = [name for name in required_secrets if not os.getenv(name)]
    if missing:
        raise RuntimeError("Missing production integration secrets: " + ", ".join(missing))

read_cache = TTLLRUCache(maxsize=512, default_ttl_sec=20.0)
partner_re_cb = CircuitBreaker(name="partner-re-disbursal-gateway", failure_threshold=3, recovery_timeout_sec=4.0)
meta_wa_cb = CircuitBreaker(name="meta-whatsapp-v26-cloud", failure_threshold=3, recovery_timeout_sec=4.0)
event_bus = EventBus()
dispatch_queue = DurableMessageQueueWithDLQ(name="galla-qstash-dispatch", max_retries=2)
lock_manager = DistributedLockManager()
account_store = CreditAccountConcurrencyStore(BACKEND_ROOT / "galla_accounts.db")
saga_orchestrator = DisbursalSagaOrchestrator(account_store, lock_manager)
leader_cron = LeaderElectorAndCronScheduler(node_id=NODE_ID, lock_mgr=lock_manager)
db_lab = IndexedQueryAndReplicaLab(BACKEND_ROOT / "replica_lab")
idempotency_store: dict[str, tuple[str, dict[str, Any]]] = {}  # compatibility cache; DB is source of truth
kfs_pdf_cache: dict[str, bytes] = {}
kfs_json_cache: dict[str, dict[str, Any]] = {}
stacked_invoices_by_merchant: dict[str, list[dict[str, Any]]] = {}

# Demo merchant store supports pre-seeded profiles and custom CSVs uploaded during this process.
merchant_histories: dict[str, Any] = dict(_bundle["demo_histories"])
merchant_profiles: dict[str, dict[str, Any]] = {
    "M0000": {**meta_df[meta_df["merchant_id"] == "M0000"].iloc[0].to_dict(), "shop_name": "Sharma Medicos (Pharmacy)", "city": "Ghaziabad, NCR", "opening_cash": 55000.0, "default_invoice": "01_metro_pharma_gst_invoice.pdf"},
    "M0001": {**meta_df[meta_df["merchant_id"] == "M0001"].iloc[0].to_dict(), "shop_name": "Bansal Digital & Mobile Gallery", "city": "Gurugram, NCR", "opening_cash": 78000.0, "default_invoice": "02_apex_electronics_gst_invoice.pdf"},
    "M0002": {**meta_df[meta_df["merchant_id"] == "M0002"].iloc[0].to_dict(), "shop_name": "Gupta Kirana & Wholesale", "city": "Noida Sec 62", "opening_cash": 48000.0, "default_invoice": "03_bharat_kirana_wholesale_invoice.pdf"},
}


class StressTestRequest(BaseModel):
    demand_shock_pct: float = -30.0
    supplier_inflation_pct: float = 15.0
    p2m_migration_boost_pct: float = 0.0


class MdrArbitrageRequest(BaseModel):
    merchant_id: str = "M0001"
    monthly_large_p2m_gmv_inr: float = 350000.0
    avg_large_ticket_inr: float = 3500.0
    supplier_cash_discount_pct: float = 2.0


class DisbursalRequest(BaseModel):
    merchant_id: str
    lender_re_name: str
    supplier_name: str
    supplier_gstin: str
    supplier_bank_beneficiary: str
    invoice_no: str
    sanctioned_drawdown_inr: float = Field(gt=0)
    tenor_days: int = 14
    interest_rate_pa_pct: float
    processing_fee_inr: float
    interest_cost_inr: float
    total_credit_cost_inr: float
    kfs_all_in_apr_pct: float
    cooling_off_period_days: int = 3
    optimal_flex_sweep_pct: float = 8.0
    early_discount_savings_inr: float = 0.0
    net_merchant_profit_inr: float = 0.0


class CoolingOffExitRequest(BaseModel):
    days_held: int = Field(default=1, ge=1, le=30)


class DPDPConsentRequest(BaseModel):
    scope: str
    granted: bool


@app.get("/api/v1/health")
def health() -> dict[str, Any]:
    return {
        "status": "OK",
        "product": "Paytm Galla Autopilot",
        "version": "6.1.0",
        "boot_load_ms": boot_load_ms,
        "forecaster_metrics": forecaster_metrics,
        "underwriter_metrics": underwriter_metrics,
        "audit_integrity": ledger.verify_integrity(),
        "runtime_store": runtime_store.snapshot(),
        "cache_runtime": runtime_cache.snapshot(),
        "signing_key_mode": signing_key_mode,
        "execution_environment": "SANDBOX_ONLY",
    }


@app.get("/api/v1/merchants")
def list_merchants() -> list[dict[str, Any]]:
    cached_merchants = runtime_cache.get_json("galla:cache:merchants:list:v1")
    if cached_merchants is not None:
        return cached_merchants
    out: list[dict[str, Any]] = []
    with _state_lock:
        items = list(merchant_profiles.items())
    for mid, prof in items:
        scored = underwriter.score_merchant_with_attribution(prof)
        hist = merchant_histories[mid]
        baseline = forecaster.forecast_14_days_and_cliff(hist, opening_cash_inr=float(prof["opening_cash"]), scheduled_invoices=[])
        out.append({
            **prof,
            "underwriting_summary": scored,
            "baseline_safe_to_spend_inr": baseline["safe_to_spend_today_inr"],
            "soundbox_morning_brief": build_soundbox_morning_brief(str(prof["shop_name"]), baseline["safe_to_spend_today_inr"], False),
            "stacked_invoice_count": len(stacked_invoices_by_merchant.get(mid, [])),
        })
    runtime_cache.set_json("galla:cache:merchants:list:v1", jsonable_encoder(out), ttl_seconds=10)
    return out


@app.post("/api/v1/galla/upload-merchant-csv")
async def upload_merchant_csv(
    shop_name: str = Form(default="Custom Live Store"),
    segment: str = Form(default="KIRANA_WHOLESALE"),
    tenure_months: int = Form(default=10),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    raw = await file.read()
    try:
        hist_df, meta = parse_uploaded_merchant_csv(
            raw, shop_name=shop_name, segment=segment, tenure_months=tenure_months
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    mid = meta["merchant_id"]
    with _state_lock:
        merchant_histories[mid] = hist_df
        merchant_profiles[mid] = meta
    runtime_cache.invalidate("galla:cache:merchants:list:v1")
    scored = underwriter.score_merchant_with_attribution(meta)
    baseline = forecaster.forecast_14_days_and_cliff(hist_df, opening_cash_inr=float(meta["opening_cash"]), scheduled_invoices=[])
    audit = ledger.append("CUSTOM_MERCHANT_CSV_INGESTED", mid, {"rows": len(hist_df), "cold_start": meta["cold_start_mode"]})
    return {
        "merchant": {**meta, "underwriting_summary": scored, "baseline_safe_to_spend_inr": baseline["safe_to_spend_today_inr"]},
        "audit_event": audit,
    }


@app.get("/api/v1/fixtures/{filename}")
def get_fixture_file(filename: str) -> Response:
    safe = Path(filename).name
    target = FIXTURES_DIR / safe
    if not target.exists():
        raise HTTPException(status_code=404, detail=f"Fixture not found: {safe}")
    media = "application/pdf" if target.suffix == ".pdf" else "text/csv"
    return Response(content=target.read_bytes(), media_type=media)


@app.post("/api/v1/galla/analyze-invoice-and-cliff")
async def analyze_invoice_and_cliff(
    merchant_id: str = Form(default="M0000"),
    opening_cash_inr: float = Form(default=55000.0),
    demand_shock_pct: float = Form(default=0.0),
    stack_with_existing: bool = Form(default=False),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    t0 = time.perf_counter()
    pdf_bytes = await file.read()
    try:
        inv = parse_gst_invoice_pdf(pdf_bytes, deduplicator=deduplicator)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    t1 = time.perf_counter()

    with _state_lock:
        if merchant_id not in merchant_profiles:
            raise HTTPException(status_code=404, detail=f"Merchant not found: {merchant_id}")
        m_meta = dict(merchant_profiles[merchant_id])
        m_hist = merchant_histories[merchant_id]
        if stack_with_existing and not inv["deduplication"]["duplicate_detected"]:
            queue = list(stacked_invoices_by_merchant.get(merchant_id, []))
            queue.append(inv)
            stacked_invoices_by_merchant[merchant_id] = queue
        else:
            queue = [inv]
            if not inv["deduplication"]["duplicate_detected"]:
                stacked_invoices_by_merchant[merchant_id] = [inv]

    cliff = forecaster.forecast_14_days_and_cliff(
        m_hist, opening_cash_inr=opening_cash_inr, scheduled_invoices=queue, demand_shock_pct=demand_shock_pct
    )
    total_disc = round(sum(float(i.get("early_payment_savings_inr", 0.0)) for i in queue), 2)
    drawdown = max(15000.0, cliff["working_capital_gap_inr"])
    offers = underwriter.generate_illustrative_lender_offer_scenarios(
        m_meta,
        requested_drawdown_inr=drawdown,
        tenor_days=14,
        early_discount_savings_inr=total_disc,
        direct_to_supplier_gstin=inv["supplier_gstin"] if inv["direct_to_supplier_disbursal_eligible"] else "",
    )

    daily_preview = [d["p50_inflow_inr"] for d in cliff["forecast_14d"]]
    if len(daily_preview) >= 6:
        daily_preview[5] = round(float(m_meta["weekday_floor_p10"]) * 0.30, 2)
    best_offer = offers["illustrative_lender_offer_scenarios"][0] if offers["illustrative_lender_offer_scenarios"] else None
    shield = simulate_flex_edi_slow_day_shield(
        daily_sales_series=daily_preview,
        weekday_floor_p10=float(m_meta["weekday_floor_p10"]),
        drawdown_plus_cost_inr=(best_offer["sanctioned_drawdown_inr"] + best_offer["total_credit_cost_inr"]) if best_offer else drawdown,
        flex_sweep_pct=best_offer["optimal_flex_sweep_pct"] if best_offer else 8.0,
    )
    t2 = time.perf_counter()
    audit = ledger.append(
        "INVOICE_CLIFF_SCORED",
        merchant_id,
        {
            "invoice_no": inv["invoice_no"],
            "gstin": inv["supplier_gstin"],
            "mod36_valid": inv["gstin_validation"]["valid_mod36_checksum"],
            "duplicate": inv["deduplication"]["duplicate_detected"],
            "stacked_count": len(queue),
            "gap_inr": cliff["working_capital_gap_inr"],
        },
    )

    runtime_store.enqueue_outbox("galla.invoice.analyzed", {
        "merchant_id": merchant_id, "invoice_no": inv["invoice_no"],
        "audit_event_id": audit["event_id"], "working_capital_gap_inr": cliff["working_capital_gap_inr"],
    })

    return {
        "invoice": inv,
        "stacked_invoices": queue,
        "cashflow_cliff": cliff,
        "illustrative_lender_offers": offers,
        "slow_day_shield_comparison": shield,
        "soundbox_morning_brief": build_soundbox_morning_brief(str(m_meta["shop_name"]), cliff["safe_to_spend_today_inr"], cliff["cliff_detected"], cliff["working_capital_gap_inr"], cliff["cliff_date"], total_disc),
        "telemetry": {
            "pdf_parse_ms": round((t1 - t0) * 1000.0, 2),
            "ml_inference_ms": round((t2 - t1) * 1000.0, 2),
            "total_ms": round((t2 - t0) * 1000.0, 2),
            "audit_event_id": audit["event_id"],
            "merkle_root": audit["merkle_root"],
            "llm_calls_used": 0,
        },
    }


@app.post("/api/v1/galla/disburse")
def execute_direct_to_supplier_disbursal(
    req: DisbursalRequest,
    x_idempotency_key: str | None = Header(default=None),
) -> dict[str, Any]:
    """
    Sandbox supplier-payment instruction only; no real lender approval or money movement.
    The regulated RE must approve the credit and execute direct-to-end-beneficiary payment.
    - Persistent X-Idempotency-Key claim (409 for changed payload or in-flight replay)
    - Append-only demo audit proof and a signed KFS preview, not an RE-issued final KFS
    """
    req_dict = req.model_dump()
    req_hash = hashlib.sha256(json.dumps(req_dict, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    idem_key = (x_idempotency_key or "").strip()
    if idem_key:
        claim = runtime_store.claim_idempotency(idem_key, req_hash)
        if claim["status"] == "CONFLICT":
            raise HTTPException(status_code=409, detail="Idempotency key was already used with a different request payload.")
        if claim["status"] == "REPLAY":
            replay = dict(claim["response"])
            replay["idempotent_replay"] = True
            return replay
        if claim["status"] in {"IN_PROGRESS", "STALE_PROCESSING"}:
            raise HTTPException(status_code=409, detail="A request with this idempotency key is still processing or needs reconciliation. Do not submit a new key until its outcome is checked.")
        if claim["status"] != "CLAIMED":
            raise HTTPException(status_code=503, detail="Could not safely claim this idempotent request. Retry with the same key.")

    with _state_lock:
        prof = merchant_profiles.get(req.merchant_id)
        if not prof:
            raise HTTPException(status_code=404, detail="Merchant not found")
        merchant_name = str(prof["shop_name"])

    loan_id = f"GAL-{uuid.uuid4().hex[:8].upper()}"
    now_utc = datetime.now(timezone.utc).isoformat()
    disbursal = {
        "loan_id": loan_id,
        "status": "SANDBOX_PAYMENT_INSTRUCTION_CREATED",
        "execution_environment": "SANDBOX_ONLY",
        "real_funds_moved": False,
        "partner_adapter": "SandboxFundingRail",
        "external_transfer_reference": None,
        "next_step": "A regulated lender and sponsoring bank must authorize and execute the transfer through their approved APIs.",
        "created_utc": now_utc,
        "merchant_id": req.merchant_id,
        "merchant_name": merchant_name,
        "lsp_pool_passthrough": False,
        **req_dict,
    }

    audit = ledger.append("DIRECT_SUPPLIER_DISBURSAL", req.merchant_id, {"loan_id": loan_id, "lender": req.lender_re_name, "amount_inr": req.sanctioned_drawdown_inr, "supplier_gstin": req.supplier_gstin})
    signed_bundle = sign_ed25519(disbursal, signing_key)
    kfs_pdf = render_signed_kfs_pdf(disbursal, signed_bundle, audit["merkle_root"])
    dlg_tracker.record_disbursal(disbursal)

    resp = {
        "disbursal": disbursal,
        "idempotent_replay": False,
        "kfs_pdf_url": f"/api/v1/galla/kfs/{loan_id}.pdf",
        "signed_kfs": signed_bundle,
        "audit_event": audit,
        "dlg_snapshot": dlg_tracker.snapshot(float(underwriter_metrics["portfolio_expected_loss_pct"])),
    }
    with _state_lock:
        kfs_pdf_cache[loan_id] = kfs_pdf
        kfs_json_cache[loan_id] = signed_bundle
        if idem_key:
            idempotency_store[idem_key] = (req_hash, resp)
    runtime_store.save_loan_artifact(loan_id, kfs_pdf, signed_bundle)
    if idem_key:
        runtime_store.complete_idempotency(idem_key, resp)
    runtime_store.enqueue_outbox("galla.sandbox.payment_instruction.created", {
        "loan_id": loan_id, "merchant_id": req.merchant_id,
        "supplier_gstin": req.supplier_gstin, "amount_inr": req.sanctioned_drawdown_inr,
        "real_funds_moved": False,
    })
    return resp


@app.get("/api/v1/galla/kfs/{loan_id}.pdf")
def download_kfs_pdf(loan_id: str) -> Response:
    pdf_bytes = kfs_pdf_cache.get(loan_id) or runtime_store.get_loan_pdf(loan_id)
    if not pdf_bytes:
        raise HTTPException(status_code=404, detail=f"KFS PDF not found for loan {loan_id}")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="paytm_galla_rbi_kfs_{loan_id}.pdf"'},
    )


@app.post("/api/v1/galla/cooling-off-exit/{loan_id}")
def exercise_cooling_off_exit(loan_id: str, req: CoolingOffExitRequest) -> dict[str, Any]:
    with _state_lock:
        disb = dlg_tracker.active_disbursals.get(loan_id)
    if not disb:
        raise HTTPException(status_code=404, detail=f"Loan {loan_id} not found")
    calc = calculate_cooling_off_exit_payoff(
        principal_inr=float(disb["sanctioned_drawdown_inr"]),
        interest_rate_pa_pct=float(disb["interest_rate_pa_pct"]),
        days_held=req.days_held,
        cooling_off_days=int(disb["cooling_off_period_days"]),
        processing_fee_retained_inr=float(disb["processing_fee_inr"]),
    )
    if not calc["within_cooling_off"]:
        raise HTTPException(status_code=400, detail=calc["reason"])
    updated = dlg_tracker.mark_cooling_off_exit(loan_id, calc)
    audit = ledger.append("COOLING_OFF_ZERO_PENALTY_EXIT", str(disb["merchant_id"]), {"loan_id": loan_id, "payoff_inr": calc["total_exit_payoff_inr"]})
    return {
        "disbursal": updated,
        "cooling_off_calculation": calc,
        "audit_event": audit,
        "dlg_snapshot": dlg_tracker.snapshot(float(underwriter_metrics["portfolio_expected_loss_pct"])),
    }


@app.post("/api/v1/galla/mdr-arbitrage")
def mdr_arbitrage(req: MdrArbitrageRequest) -> dict[str, Any]:
    with _state_lock:
        prof = merchant_profiles.get(req.merchant_id)
    if not prof:
        raise HTTPException(status_code=404, detail="Merchant not found")
    return compute_mdr_to_credit_arbitrage(
        underwriter,
        prof,
        monthly_large_p2m_gmv_inr=req.monthly_large_p2m_gmv_inr,
        avg_large_ticket_inr=req.avg_large_ticket_inr,
        supplier_cash_discount_pct=req.supplier_cash_discount_pct,
    )


@app.post("/api/v1/galla/stress-test")
def stress_test(req: StressTestRequest) -> dict[str, Any]:
    t0 = time.perf_counter()
    res = run_macro_stress_test(
        underwriter,
        meta_df,
        demand_shock_pct=req.demand_shock_pct,
        supplier_inflation_pct=req.supplier_inflation_pct,
        p2m_migration_boost_pct=req.p2m_migration_boost_pct,
    )
    res["compute_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
    return res


@app.post("/api/v1/galla/run-benchmark")
def run_benchmark(total_requests: int = Query(default=500, ge=50, le=2000)) -> dict[str, Any]:
    return run_isolated_underwriting_benchmark(
        underwriter, merchant_profiles["M0000"], ledger.count, total_requests=total_requests
    )


@app.get("/api/v1/galla/dlg-disclosure")
def get_signed_dlg_disclosure() -> dict[str, Any]:
    snap = dlg_tracker.snapshot(float(underwriter_metrics["portfolio_expected_loss_pct"]))
    return sign_ed25519(snap, signing_key)


@app.get("/api/v1/galla/audit/integrity")
def get_audit_integrity() -> dict[str, Any]:
    return {"integrity": ledger.verify_integrity(), "recent_events": ledger.recent(limit=12)}


@app.get("/api/v1/galla/audit/merkle-proof/{event_id}")
def get_audit_merkle_proof(event_id: int) -> dict[str, Any]:
    try:
        return ledger.get_merkle_proof(event_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/v1/galla/dpdp")
def get_dpdp() -> dict[str, Any]:
    return dpdp_vault.snapshot()


@app.post("/api/v1/galla/dpdp/consent")
def update_dpdp(req: DPDPConsentRequest) -> dict[str, Any]:
    try:
        return dpdp_vault.update(req.scope, req.granted)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/galla/dpdp/erase-optional")
def erase_dpdp() -> dict[str, Any]:
    return dpdp_vault.preview_optional_fixture_erasure()


@app.post("/api/v1/galla/reset")
def reset_all() -> dict[str, str]:
    if APP_ENV == "production":
        raise HTTPException(status_code=403, detail="Demo reset is disabled in production.")
    with _state_lock:
        idempotency_store.clear()
        stacked_invoices_by_merchant.clear()
    deduplicator.reset()
    dlg_tracker.reset()
    dpdp_vault.reset()
    autopilot.reset()
    read_cache.clear()
    runtime_cache.clear()
    runtime_store.reset_demo_state()
    partner_re_cb.reset()
    meta_wa_cb.reset()
    dispatch_queue.reset()
    account_store.seed_defaults()
    ledger.reset()
    return {"status": "RESET_COMPLETE"}


class WhatsAppBillRequest(BaseModel):
    merchant_id: str = "M0000"
    opening_cash_inr: float = 55000.0
    message_text: str


@app.post("/api/v1/galla/analyze-whatsapp-bill")
def analyze_whatsapp_bill(req: WhatsAppBillRequest) -> dict[str, Any]:
    """Parse a sample Hinglish supplier message and run the 14-day cashflow and funding-scenario pipeline."""
    t0 = time.perf_counter()
    try:
        inv = parse_whatsapp_hinglish_bill(req.message_text, deduplicator=deduplicator)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    t1 = time.perf_counter()

    with _state_lock:
        if req.merchant_id not in merchant_profiles:
            raise HTTPException(status_code=404, detail=f"Merchant not found: {req.merchant_id}")
        m_meta = dict(merchant_profiles[req.merchant_id])
        m_hist = merchant_histories[req.merchant_id]

    cliff = forecaster.forecast_14_days_and_cliff(m_hist, opening_cash_inr=req.opening_cash_inr, scheduled_invoices=[inv])
    drawdown = max(15000.0, cliff["working_capital_gap_inr"])
    offers = underwriter.generate_illustrative_lender_offer_scenarios(
        m_meta,
        requested_drawdown_inr=drawdown,
        tenor_days=14,
        early_discount_savings_inr=inv["early_payment_savings_inr"],
        direct_to_supplier_gstin=inv["supplier_gstin"] if inv["direct_to_supplier_disbursal_eligible"] else "",
    )
    daily_preview = [d["p50_inflow_inr"] for d in cliff["forecast_14d"]]
    if len(daily_preview) >= 6:
        daily_preview[5] = round(float(m_meta["weekday_floor_p10"]) * 0.30, 2)
    best = offers["illustrative_lender_offer_scenarios"][0] if offers["illustrative_lender_offer_scenarios"] else None
    shield = simulate_flex_edi_slow_day_shield(
        daily_sales_series=daily_preview,
        weekday_floor_p10=float(m_meta["weekday_floor_p10"]),
        drawdown_plus_cost_inr=(best["sanctioned_drawdown_inr"] + best["total_credit_cost_inr"]) if best else drawdown,
        flex_sweep_pct=best["optimal_flex_sweep_pct"] if best else 8.0,
    )
    t2 = time.perf_counter()
    audit = ledger.append("WHATSAPP_BILL_SCORED", req.merchant_id, {"invoice_no": inv["invoice_no"], "amount_inr": inv["amount_inr"], "mod36_valid": inv["gstin_validation"]["valid_mod36_checksum"]})
    return {
        "invoice": inv,
        "stacked_invoices": [inv],
        "cashflow_cliff": cliff,
        "illustrative_lender_offers": offers,
        "slow_day_shield_comparison": shield,
        "soundbox_morning_brief": build_soundbox_morning_brief(
            str(m_meta["shop_name"]), cliff["safe_to_spend_today_inr"], cliff["cliff_detected"],
            cliff["working_capital_gap_inr"], cliff["cliff_date"], inv["early_payment_savings_inr"],
        ),
        "telemetry": {
            "pdf_parse_ms": round((t1 - t0) * 1000.0, 2),
            "ml_inference_ms": round((t2 - t1) * 1000.0, 2),
            "total_ms": round((t2 - t0) * 1000.0, 2),
            "audit_event_id": audit["event_id"],
            "merkle_root": audit["merkle_root"],
            "llm_calls_used": 0,
        },
    }


@app.post("/api/v1/galla/adversarial-drills")
def api_run_adversarial_drills() -> dict[str, Any]:
    return run_5_adversarial_drills(forecaster, underwriter, meta_df, FIXTURES_DIR)


class MandateUpdateRequest(BaseModel):
    enabled: bool = True
    max_single_disbursal_inr: float = 200000.0
    min_net_arbitrage_profit_inr: float = 1000.0
    max_flex_edi_sweep_pct: float = 12.0


@app.get("/api/v1/galla/cadence/{merchant_id}")
def api_get_counterparty_cadence(merchant_id: str) -> dict[str, Any]:
    """CADENCE-inspired heuristic for counterparty recurrence and missing-payment early warning."""
    return analyze_counterparty_cadence(default_counterparty_streams(merchant_id), current_day_index=180)


@app.get("/api/v1/galla/autopilot/mandate")
def api_get_mandate() -> dict[str, Any]:
    return {
        "signed_mandate": autopilot.signed_mandate,
        "execution_log": autopilot.execution_log[:10],
    }


@app.post("/api/v1/galla/autopilot/mandate")
def api_update_mandate(req: MandateUpdateRequest) -> dict[str, Any]:
    signed = autopilot.update_mandate(
        enabled=req.enabled,
        max_single_disbursal_inr=req.max_single_disbursal_inr,
        min_net_arbitrage_profit_inr=req.min_net_arbitrage_profit_inr,
        max_flex_edi_sweep_pct=req.max_flex_edi_sweep_pct,
    )
    ledger.append("SCOPED_TREASURY_MANDATE_UPDATED", "M0000", req.model_dump())
    runtime_cache.invalidate("galla:cache:uw:M0000")
    runtime_store.enqueue_outbox("galla.mandate.updated", {"merchant_id": "M0000", "enabled": req.enabled})
    return {"signed_mandate": signed, "execution_environment": "SANDBOX_ONLY"}


@app.post("/api/v1/galla/autopilot/execute-cycle")
def api_execute_autopilot_cycle(merchant_id: str = Query(default="M0000")) -> dict[str, Any]:
    """
    Runs a deterministic three-case sandbox decision walkthrough using sample merchant data.
    It demonstrates a passing supplier-instruction preview, a duplicate-invoice abort and
    a malformed/low-benefit bill abort. No lender or payment rail is contacted.
    """
    with _state_lock:
        if merchant_id not in merchant_profiles:
            raise HTTPException(status_code=404, detail="Merchant not found")
        prof = dict(merchant_profiles[merchant_id])
        hist = merchant_histories[merchant_id]

    local_dedup = InvoiceDeduplicator()
    cadence = analyze_counterparty_cadence(default_counterparty_streams(merchant_id), current_day_index=180)
    el_pct = float(underwriter_metrics["portfolio_expected_loss_pct"])

    # Event 1: Use the selected merchant's own sector fixture when available.
    # Uploaded merchants without a fixture fall back to the pharmacy sample.
    fixture_name = Path(str(prof.get("default_invoice", "01_metro_pharma_gst_invoice.pdf"))).name
    fixture_path = FIXTURES_DIR / fixture_name
    if not fixture_path.is_file():
        fixture_path = FIXTURES_DIR / "01_metro_pharma_gst_invoice.pdf"
    pdf_raw = fixture_path.read_bytes()
    inv1 = parse_gst_invoice_pdf(pdf_raw, deduplicator=local_dedup)
    cliff1 = forecaster.forecast_14_days_and_cliff(hist, opening_cash_inr=float(prof["opening_cash"]), scheduled_invoices=[inv1])
    res1 = autopilot.evaluate_sandbox_decision(
        merchant_profile=prof, invoice=inv1, cliff_gap_inr=cliff1["working_capital_gap_inr"],
        underwriter=underwriter, portfolio_el_pct=el_pct, ledger=ledger, dlg_tracker=dlg_tracker, kfs_pdf_cache=kfs_pdf_cache,
    )

    # Event 2: Replayed sample invoice -> duplicate guard abort.
    inv2 = parse_gst_invoice_pdf(pdf_raw, deduplicator=local_dedup)
    res2 = autopilot.evaluate_sandbox_decision(
        merchant_profile=prof, invoice=inv2, cliff_gap_inr=cliff1["working_capital_gap_inr"],
        underwriter=underwriter, portfolio_el_pct=el_pct, ledger=ledger, dlg_tracker=dlg_tracker, kfs_pdf_cache=kfs_pdf_cache,
    )

    # Event 3: Low-benefit or invalid-GSTIN sample -> policy guard abort.
    inv3 = parse_whatsapp_hinglish_bill(
        "Urgent supplier bill WA-2026-4411 Rs 95,000 due 2026-12-19, 0.2% cash discount, GSTIN 07AABCM4821K1Z0",
        deduplicator=local_dedup,
    )
    res3 = autopilot.evaluate_sandbox_decision(
        merchant_profile=prof, invoice=inv3, cliff_gap_inr=42000.0,
        underwriter=underwriter, portfolio_el_pct=el_pct, ledger=ledger, dlg_tracker=dlg_tracker, kfs_pdf_cache=kfs_pdf_cache,
    )

    return {
        "cadence_early_warning": cadence,
        "sandbox_events": [res1, res2, res3],
        "dlg_snapshot": dlg_tracker.snapshot(el_pct),
    }


@app.get("/api/v1/galla/autopilot/stream")
async def api_autopilot_live_stream(merchant_id: str = Query(default="M0000")) -> StreamingResponse:
    """FastAPI SSE demonstration showing synthetic events and sandbox decision outcomes."""
    cycle = api_execute_autopilot_cycle(merchant_id=merchant_id)
    cadence = cycle["cadence_early_warning"]
    ev1, ev2, ev3 = cycle["sandbox_events"]

    async def _gen():
        timeline = [
            {"step": 1, "stage": "SOUNDBOX_TICK", "severity": "INFO", "title": "Sample merchant payment event: Rs. 3,400", "detail": "Synthetic event for demonstration; MDR and underwriting inputs are policy-configurable."},
            {"step": 2, "stage": "CADENCE_WARNING", "severity": "AMBER", "title": f"CADENCE Missing Payment Alert: City Clinic B2B Buyer 5 Days Overdue (P_churn=0.88)", "detail": f"Missing inflow risk: Rs.{cadence['missing_expected_inflow_risk_inr']:,.0f} | Upcoming 7d obligations: Rs.{cadence['predicted_7d_recurring_obligations_inr']:,.0f}"},
            {"step": 3, "stage": "SANDBOX_INSTRUCTION", "severity": "SUCCESS", "title": f"{ev1['decision']} ({ev1.get('loan_id', '')})", "detail": ev1["reason"], "kfs_pdf_url": ev1.get("kfs_pdf_url", ""), "latency_ms": ev1["latency_ms"]},
            {"step": 4, "stage": "AUTOPILOT_ABORT", "severity": "BLOCKED", "title": f"{ev2['decision']}", "detail": ev2["reason"], "latency_ms": ev2["latency_ms"]},
            {"step": 5, "stage": "AUTOPILOT_ABORT", "severity": "BLOCKED", "title": f"{ev3['decision']}", "detail": ev3["reason"], "latency_ms": ev3["latency_ms"]},
        ]
        for item in timeline:
            yield f"data: {json.dumps(item)}\n\n"
            await asyncio.sleep(0.45)

    return StreamingResponse(_gen(), media_type="text/event-stream")


class SplitSettlementRequest(BaseModel):
    merchant_id: str = "M0000"
    daily_customer_inflow_inr: float = Field(ge=0)
    active_loan_outstanding_inr: float = 64000.0
    flex_sweep_pct: float = 8.0
    partner_bank: str = "HDFC"


class PurposeCheckRequest(BaseModel):
    supplier_mcc: str = "5122"
    sanctioned_purpose: str = "WORKING_CAPITAL_INVENTORY"
    supplier_gstin_valid: bool = True


@app.post("/api/v1/galla/split-settlement")
def api_split_settlement(req: SplitSettlementRequest) -> dict[str, Any]:
    """Sandbox calculator for a proposed multi-bank split-settlement and slow-day shield policy."""
    with _state_lock:
        prof = merchant_profiles.get(req.merchant_id, merchant_profiles["M0000"])
    return route_paytm_split_settlement(
        daily_customer_inflow_inr=req.daily_customer_inflow_inr,
        weekday_floor_p10_inr=float(prof["weekday_floor_p10"]),
        active_loan_outstanding_inr=req.active_loan_outstanding_inr,
        flex_sweep_pct=req.flex_sweep_pct,
        partner_bank=req.partner_bank,
    )


@app.post("/api/v1/galla/npci-purpose-check")
def api_npci_purpose_check(req: PurposeCheckRequest) -> dict[str, Any]:
    return validate_npci_credit_line_purpose(
        supplier_mcc=req.supplier_mcc,
        sanctioned_purpose=req.sanctioned_purpose,
        supplier_gstin_valid=req.supplier_gstin_valid,
    )


@app.get("/api/v1/galla/collect-before-credit/{merchant_id}")
def api_collect_before_credit(
    merchant_id: str,
    working_capital_gap_inr: float = Query(default=64884.0, ge=0),
) -> dict[str, Any]:
    """Prepare an unverified payment-URI preview and reminder draft for a modeled overdue receivable."""
    with _state_lock:
        prof = merchant_profiles.get(merchant_id, merchant_profiles["M0000"])
    cadence = analyze_counterparty_cadence(default_counterparty_streams(merchant_id), current_day_index=180)
    overdue = next((s for s in cadence["streams"] if s["status"] == "MISSING_EXPECTED_INFLOW"), None)
    if not overdue:
        return {"overdue_found": False, "message": "All recurring B2B buyers are currently on schedule."}
    action = build_collect_before_credit_action(
        merchant_vpa=f"{merchant_id.lower()}.store@pthdfc",
        merchant_name=str(prof["shop_name"]),
        overdue_counterparty=str(overdue["counterparty"]),
        overdue_amount_inr=float(overdue["avg_amount_inr"]),
        days_overdue=int(overdue["days_overdue"]),
        working_capital_gap_inr=working_capital_gap_inr,
    )
    return {"overdue_found": True, **action}


@app.get("/api/v1/galla/uli-packet/{merchant_id}")
def api_uli_packet(merchant_id: str, drawdown_inr: float = Query(default=64000.0, gt=0)) -> dict[str, Any]:
    with _state_lock:
        prof = merchant_profiles.get(merchant_id, merchant_profiles["M0000"])
    uw = underwriter.score_merchant_with_attribution(prof)
    inv = parse_gst_invoice_pdf((FIXTURES_DIR / "01_metro_pharma_gst_invoice.pdf").read_bytes())
    return build_uli_origination_packet(merchant=prof, invoice=inv, underwriting=uw, drawdown_inr=drawdown_inr)


# ------------------------------------------------------------------
# DISTRIBUTED SYSTEMS, RESILIENCE, SAGA, DB LAB, WEBHOOKS & WEBSOCKET ROUTES
# ------------------------------------------------------------------
class SagaDemoRequest(BaseModel):
    merchant_id: str = "M0000"
    drawdown_inr: float = 45000.0
    supplier_gstin: str = "07AABCM4821K1ZH"
    simulate_step3_bank_failure: bool = True


class WhatsAppTemplateRequest(BaseModel):
    to_e164: str = "919876543210"
    template_name: str = "paytm_galla_collect_before_credit"
    buyer_name: str = "City Clinic & Nursing Home"
    amount_inr: float = Field(default=38000.0, gt=0)
    days_overdue: int = Field(default=5, ge=0)
    consent_reference: str | None = None


class WhatsAppConsentRequest(BaseModel):
    phone_e164: str = Field(min_length=8, max_length=24)
    purpose: str = Field(default="COLLECTION_REMINDER", min_length=3, max_length=80)
    consent_reference: str = Field(min_length=6, max_length=180)
    active: bool = True


def _require_shared_secret(expected_env: str, supplied: str, *, allow_unconfigured_demo: bool = False) -> None:
    expected = os.getenv(expected_env, "").strip()
    if not expected:
        if APP_ENV != "production" and allow_unconfigured_demo:
            return
        raise HTTPException(status_code=503, detail=f"{expected_env} is not configured.")
    if not supplied or not hmac.compare_digest(expected, supplied):
        raise HTTPException(status_code=401, detail="Invalid integration credential.")


@app.get("/api/v1/sys/overview")
def api_sys_overview(merchant_id: str = Query(default="M0000")) -> dict[str, Any]:
    """Unified Distributed Systems Telemetry Snapshot (Cache, Circuit Breakers, Leader, CAP, Shards, DLQ)."""
    cache_key = f"uw:{merchant_id}"
    cached_uw = runtime_cache.get_json("galla:cache:" + cache_key)
    if cached_uw is None:
        prof = merchant_profiles.get(merchant_id, merchant_profiles["M0000"])
        cached_uw = underwriter.score_merchant_with_attribution(prof)
        runtime_cache.set_json("galla:cache:" + cache_key, cached_uw, ttl_seconds=20)

    return {
        "node_id": NODE_ID,
        "cache": runtime_cache.snapshot(),
        "runtime_store": runtime_store.snapshot(),
        "circuit_breakers": [partner_re_cb.snapshot(), meta_wa_cb.snapshot()],
        "leader_and_cap": leader_cron.elect_or_renew(),
        "cron_jobs": leader_cron.cron_jobs,
        "shard_route": db_lab.shard_router.route_merchant(merchant_id, "2026-12-15"),
        "connection_pools": {
            "primary_cp": db_lab.primary_pool.stats(),
            "read_replica_ap": db_lab.replica_pool.stats(),
            "last_replication_lag_ms": db_lab.last_replication_lag_ms,
        },
        "message_queue_dlq": dispatch_queue.snapshot(),
        "active_distributed_locks": lock_manager.active_locks(),
        "recent_events": event_bus.recent(limit=10),
        "recent_sagas": saga_orchestrator.saga_log[:5],
    }


@app.post("/api/v1/sys/saga/execute")
def api_sys_saga_execute(req: SagaDemoRequest) -> dict[str, Any]:
    """Run the local four-step saga simulation, including optional payout-timeout compensation."""
    res = saga_orchestrator.execute_saga(
        merchant_id=req.merchant_id,
        drawdown_inr=req.drawdown_inr,
        supplier_gstin=req.supplier_gstin,
        simulate_step3_bank_failure=req.simulate_step3_bank_failure,
    )
    read_cache.invalidate(f"uw:{req.merchant_id}")
    event_envelope = event_bus.publish("disbursal.saga", {"saga_id": res["saga_id"], "status": res["status"], "zero_balance_leak": res["zero_balance_leak"]})
    runtime_cache.publish("galla:events", event_envelope)
    runtime_store.enqueue_outbox("disbursal.saga.completed", {"saga_id": res["saga_id"], "status": res["status"]})
    ledger.append("SAGA_EXECUTED", req.merchant_id, {"saga_id": res["saga_id"], "status": res["status"]})
    return res


@app.post("/api/v1/sys/concurrency/race-drill")
def api_sys_race_drill(threads: int = Query(default=16, ge=4, le=32)) -> dict[str, Any]:
    """Fire 16 concurrent threads on one credit account -> Optimistic CAS guarantees exactly 1 winner & 0 double-spend."""
    res = account_store.run_race_condition_drill(threads=threads, draw_amount_inr=80000.0)
    event_bus.publish("concurrency.race_drill", res)
    return res


@app.get("/api/v1/sys/db/n-plus-one-benchmark")
def api_sys_db_n_plus_one() -> dict[str, Any]:
    """Local SQLite lab comparing an N+1 query pattern with an indexed batch join and query plan."""
    repl = db_lab.write_primary_and_replicate("M0000", "2026-12-15", 24500.0)
    bench = db_lab.benchmark_n_plus_one_vs_indexed_batch()
    return {"replication_probe": repl, **bench}


@app.post("/api/v1/sys/resilience/circuit-and-dlq-drill")
def api_sys_circuit_and_dlq_drill() -> dict[str, Any]:
    """
    Local fault-injection drill demonstrating breaker transitions and retry exhaustion into a DLQ state.
    """
    partner_re_cb.reset()
    attempts_log: list[dict[str, Any]] = []
    for i in range(4):
        try:
            partner_re_cb.call(lambda: (_ for _ in ()).throw(ConnectionError("Upstream NBFC 503 Service Unavailable")))
        except Exception as exc:
            attempts_log.append({"call": i + 1, "cb_state": partner_re_cb.state, "error": type(exc).__name__ + ": " + str(exc)})

    msg = dispatch_queue.enqueue("qstash.nbfc.callback", {"merchant_id": "M0000", "invoice_no": "MPD-2026-8841", "amount_inr": 64884.0})
    drain = dispatch_queue.drain_with_handler(lambda _: (_ for _ in ()).throw(TimeoutError("Downstream webhook timeout")))
    event_bus.publish("dlq.routed", {"message_id": msg["message_id"], "cb_state": partner_re_cb.state})
    return {
        "circuit_breaker_trace": attempts_log,
        "circuit_breaker_snapshot": partner_re_cb.snapshot(),
        "dlq_drain_result": drain,
    }


@app.post("/api/v1/sys/dlq/republish/{message_id}")
def api_sys_dlq_republish(message_id: str) -> dict[str, Any]:
    """Republish a dead-lettered message from DLQ and process it cleanly once downstream recovers."""
    try:
        repub = dispatch_queue.republish_from_dlq(message_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    partner_re_cb.reset()
    drain = dispatch_queue.drain_with_handler(lambda m: {"reprocessed": True, "message_id": m["message_id"]})
    return {"republished": repub, "drain_result": drain}


@app.post("/api/v1/sys/cron/trigger/{job_id}")
def api_sys_trigger_cron(job_id: str, x_cron_token: str = Header(default="")) -> dict[str, Any]:
    _require_shared_secret("GALLA_CRON_TOKEN", x_cron_token, allow_unconfigured_demo=True)
    lease = runtime_cache.acquire_lease(f"cron:{job_id}", ttl_ms=60_000)
    if os.getenv("REDIS_URL") and runtime_cache.client is not None and lease is None:
        return {"job_id": job_id, "executed": False, "reason": "Another node owns the Redis-fenced cron lease."}
    try:
        res = leader_cron.trigger_cron_job(job_id)
        res["distributed_lease"] = ({"fencing_token": lease["fencing_token"], "backend": "redis"} if lease else {"backend": "process_local_demo"})
        event_envelope = event_bus.publish("cron.executed", res)
        runtime_cache.publish("galla:events", event_envelope)
        runtime_store.enqueue_outbox("cron.executed", {"job_id": job_id, "executed": res.get("executed", False)})
        return res
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        if lease:
            runtime_cache.release_lease(lease)


@app.post("/api/v1/integrations/whatsapp/consent")
def api_record_whatsapp_consent(
    req: WhatsAppConsentRequest,
    x_integration_token: str = Header(default=""),
) -> dict[str, Any]:
    """Record consent attested by a trusted Paytm/partner backend integration."""
    _require_shared_secret("GALLA_INTERNAL_API_TOKEN", x_integration_token)
    phone = req.phone_e164.strip()
    if not phone.startswith("+") or not phone[1:].isdigit():
        raise HTTPException(status_code=422, detail="phone_e164 must use +<country-code><number> format.")
    runtime_store.record_whatsapp_consent(
        phone, req.purpose, req.consent_reference, req.active, "TRUSTED_PARTNER_ATTESTATION"
    )
    return {"status": "CONSENT_RECORDED" if req.active else "CONSENT_REVOKED", "phone_e164": phone, "purpose": req.purpose}


@app.post("/api/v1/integrations/whatsapp/preview-template")
def api_preview_meta_wa_template(req: WhatsAppTemplateRequest) -> dict[str, Any]:
    """Build the exact Meta Utility Template request shape without calling Meta or sending a message."""
    payload = build_meta_whatsapp_template_payload(
        to_e164=req.to_e164,
        template_name=req.template_name,
        language_code="en",
        body_params=[req.buyer_name, f"Rs.{req.amount_inr:,.0f}", str(req.days_overdue)],
        dynamic_url_suffix=None,
    )
    return {
        "status": "PREVIEW_READY",
        "execution_environment": "SANDBOX_ONLY",
        "real_message_sent": False,
        "consent_required_for_live_send": True,
        "payload": payload,
        "message": "Payload preview only. No Meta API request was made and no WhatsApp message was sent.",
    }


@app.post("/api/v1/integrations/whatsapp/send-template")
def api_send_meta_wa_template(
    req: WhatsAppTemplateRequest,
    x_integration_token: str = Header(default=""),
) -> dict[str, Any]:
    """Dry-run by default; live sends require service auth and a persisted opt-in receipt."""
    live_credentials = bool(os.getenv("META_WA_ACCESS_TOKEN", "").strip() and os.getenv("META_WA_PHONE_NUMBER_ID", "").strip())
    if live_credentials:
        _require_shared_secret("GALLA_INTERNAL_API_TOKEN", x_integration_token)
        phone = "+" + "".join(ch for ch in req.to_e164 if ch.isdigit())
        if not req.consent_reference or not runtime_store.has_whatsapp_consent(
            phone, "COLLECTION_REMINDER", req.consent_reference
        ):
            raise HTTPException(status_code=409, detail="No active, partner-attested collection-reminder consent exists for this number.")
    elif APP_ENV == "production":
        raise HTTPException(status_code=503, detail="Live WhatsApp credentials are not provisioned; outbound messaging is disabled.")

    payload = build_meta_whatsapp_template_payload(
        to_e164=req.to_e164,
        template_name=req.template_name,
        language_code="en",
        body_params=[req.buyer_name, f"Rs.{req.amount_inr:,.0f}", str(req.days_overdue)],
        dynamic_url_suffix=None,
    )
    res = execute_with_retry_backoff(
        lambda: dispatch_meta_whatsapp_template(payload),
        max_retries=2,
        base_delay_ms=15.0,
        timeout_sec=4.0,
        circuit_breaker=meta_wa_cb,
    )
    event_bus.publish("whatsapp.outbound", {"template": req.template_name, "ok": res.get("real_message_sent", False)})
    return res


@app.get("/api/v1/webhooks/meta")
def api_meta_webhook_verify(
    hub_mode: str = Query(default="", alias="hub.mode"),
    hub_verify_token: str = Query(default="", alias="hub.verify_token"),
    hub_challenge: str = Query(default="", alias="hub.challenge"),
) -> Response:
    """Official Meta WhatsApp Cloud API Webhook Handshake Verification."""
    if hub_mode == "subscribe" and hub_verify_token == META_VERIFY_TOKEN:
        return Response(content=hub_challenge, media_type="text/plain")
    raise HTTPException(status_code=403, detail="Meta webhook verify_token mismatch.")


@app.post("/api/v1/webhooks/meta")
async def api_meta_webhook_receive(
    request: Request,
    x_hub_signature_256: str = Header(default=""),
) -> dict[str, Any]:
    """
    Inbound Meta WhatsApp Webhook:
      1. Verifies X-Hub-Signature-256 HMAC-SHA256 in constant time (401 on tampered payload)
      2. Extracts inbound Hinglish supplier bill & queues asynchronously (<10ms vs Meta's 5s SLA)
    """
    raw = await request.body()
    if not verify_meta_hub_signature(META_APP_SECRET, raw, x_hub_signature_256):
        raise HTTPException(status_code=401, detail="Invalid X-Hub-Signature-256 HMAC signature.")
    try:
        body = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=400, detail="Webhook body must be valid UTF-8 JSON.") from exc

    messages = extract_meta_whatsapp_messages(body)
    queued_items: list[dict[str, Any]] = []
    for item in messages:
        event_id = item["provider_event_id"] or hashlib.sha256(
            (item["sender_wa_id"] + item["timestamp"] + item["message_text"]).encode("utf-8")
        ).hexdigest()
        is_new = runtime_store.record_inbox("meta_whatsapp", event_id, raw)
        if not is_new:
            queued_items.append({"provider_event_id": event_id, "status": "DUPLICATE_IGNORED"})
            continue
        try:
            parsed = parse_whatsapp_hinglish_bill(item["message_text"])
            parse_status = "PARSED"
        except ValueError as exc:
            parsed = {"status": "NEEDS_REVIEW", "reason": str(exc)}
            parse_status = "NEEDS_REVIEW"
        queued = runtime_store.enqueue_outbox("meta.inbound.bill", {
            "provider_event_id": event_id,
            "sender_wa_id": item["sender_wa_id"],
            "sender_name": item["sender_name"],
            "parsed": parsed,
        })
        queued_items.append({"provider_event_id": event_id, "status": parse_status, **queued})

    # Meta status/read/delivery notifications are valid webhook events too; they are acked,
    # but only inbound text messages enter the invoice workflow.
    event_envelope = event_bus.publish("meta.webhook.verified", {"message_count": len(messages)})
    runtime_cache.publish("galla:events", event_envelope)
    return {
        "verified_hmac_sha256": True,
        "message_count": len(messages),
        "queued_items": queued_items,
        "execution_environment": "SANDBOX_ONLY",
    }


@app.post("/api/v1/webhooks/qstash/dispatch")
async def api_qstash_webhook_dispatch(
    request: Request,
    upstash_signature: str = Header(default=""),
    upstash_retried: int = Header(default=0),
    upstash_message_id: str = Header(default="msg_local"),
) -> dict[str, Any]:
    """Upstash QStash v2 Signed Callback Endpoint verifying Upstash-Signature & retry headers."""
    raw = await request.body()
    if not verify_qstash_signature(
        QSTASH_CURRENT_SIGNING_KEY, raw, upstash_signature,
        next_signing_secret=QSTASH_NEXT_SIGNING_KEY,
        expected_url=QSTASH_CALLBACK_URL or None,
    ):
        raise HTTPException(status_code=401, detail="Invalid Upstash QStash JWT signature or claims.")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=400, detail="QStash body must be valid UTF-8 JSON.") from exc
    is_new = runtime_store.record_inbox("qstash", upstash_message_id, raw)
    if not is_new:
        return {"qstash_verified": True, "duplicate": True, "upstash_message_id": upstash_message_id}
    event_envelope = event_bus.publish("qstash.delivered", {"upstash_message_id": upstash_message_id, "retried": upstash_retried})
    runtime_cache.publish("galla:events", event_envelope)
    return {"qstash_verified": True, "duplicate": False, "upstash_message_id": upstash_message_id, "upstash_retried": upstash_retried, "payload": payload}


@app.post("/api/v1/sys/webhooks/simulate-signed-roundtrip")
def api_simulate_signed_webhooks() -> dict[str, Any]:
    """1-Click Proof generating real HMAC-SHA256 Meta & QStash headers and verifying valid vs tampered bodies."""
    sample_body = json.dumps({
        "merchant_id": "M0000",
        "message_text": "Bhai Sharma ji, MPD-2026-9012 ka Rs 1,62,000 2026-12-19 tak bhej dena, 2% discount, GSTIN 07AABCM4821K1ZH",
    }).encode("utf-8")
    from .webhooks_qstash_meta import sign_hmac_sha256
    meta_sig = "sha256=" + sign_hmac_sha256(META_APP_SECRET, sample_body)
    qstash_headers = build_qstash_publish_headers(
        signing_secret=QSTASH_CURRENT_SIGNING_KEY, raw_body=sample_body, retries=3,
        callback_url=QSTASH_CALLBACK_URL or "https://galla.example/api/v1/webhooks/qstash/dispatch",
    )
    return {
        "meta_graph_api_version": "v26.0",
        "meta_hmac_valid_body": verify_meta_hub_signature(META_APP_SECRET, sample_body, meta_sig),
        "meta_hmac_tampered_body": verify_meta_hub_signature(META_APP_SECRET, sample_body + b" ", meta_sig),
        "qstash_headers": qstash_headers,
        "qstash_jwt_valid_body": verify_qstash_signature(
            QSTASH_CURRENT_SIGNING_KEY, sample_body, qstash_headers["Upstash-Signature"],
            next_signing_secret=QSTASH_NEXT_SIGNING_KEY,
            expected_url=QSTASH_CALLBACK_URL or "https://galla.example/api/v1/webhooks/qstash/dispatch",
        ),
        "qstash_jwt_tampered_body": verify_qstash_signature(
            QSTASH_CURRENT_SIGNING_KEY, sample_body + b"!", qstash_headers["Upstash-Signature"],
            next_signing_secret=QSTASH_NEXT_SIGNING_KEY,
            expected_url=QSTASH_CALLBACK_URL or "https://galla.example/api/v1/webhooks/qstash/dispatch",
        ),
    }


@app.websocket("/ws/galla/telemetry")
async def ws_galla_telemetry(websocket: WebSocket) -> None:
    """Bidirectional WebSocket streaming live Soundbox, Saga, Cache & Circuit Breaker telemetry."""
    await websocket.accept()
    try:
        for tick in range(1, 25):
            snap = {
                "tick": tick,
                "node_id": NODE_ID,
                "is_leader": leader_cron.is_leader,
                "cache_hit_rate_pct": read_cache.stats()["hit_rate_pct"],
                "cb_partner_re": partner_re_cb.state,
                "dlq_depth": dispatch_queue.snapshot()["dlq_depth"],
                "audit_events": ledger.count(),
                "utc": datetime.now(timezone.utc).isoformat(),
            }
            await websocket.send_json(snap)
            await asyncio.sleep(1.5)
    except WebSocketDisconnect:
        return
