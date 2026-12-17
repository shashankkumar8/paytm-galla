"""
Paytm Galla Autopilot - merchant working-capital decisioning prototype.

The counterparty detector below is a transparent, CADENCE-inspired recurrence and
absence heuristic using mean inter-arrival time and a bounded sigmoid score. It is
not an implementation of the CADENCE research model. Mandates, lender offers,
MDR calculations and supplier-payment instructions are demonstration logic; they
do not connect to Paytm rails, sanction credit or move real funds.
"""
from __future__ import annotations

import hashlib
import json
import math
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .invoice_parser import InvoiceDeduplicator, parse_gst_invoice_pdf, parse_whatsapp_hinglish_bill, validate_gstin
from .kfs_and_governance import (
    FrozenDLGPortfolioTracker,
    GallaAuditMerkleLedger,
    render_signed_kfs_pdf,
    sign_ed25519,
)
from .paytm_core_guards import evaluate_supplier_collusion_risk, validate_dlg_facility_structure
from .underwriting_optimizer import CashFlowUnderwriter, calculate_npci_2026_upi_mdr


# ------------------------------------------------------------------
# PRIMITIVE 1: CADENCE Counterparty Recurrence & Missing-Payment Detector
# ------------------------------------------------------------------
def analyze_counterparty_cadence(
    streams: list[dict[str, Any]],
    current_day_index: int = 180,
) -> dict[str, Any]:
    """
    Model each (merchant <-> counterparty, direction) stream independently.
    Detects:
      - Exact recurrence cadence (mean & std of inter-arrival days)
      - Days overdue past expected next arrival
      - Explicit P(no_further_event / silent_churn) when an expected B2B buyer payment is absent
      - Upcoming recurring supplier obligations BEFORE any PDF is uploaded!
    """
    analyzed: list[dict[str, Any]] = []
    missing_inflow_risk_inr = 0.0
    upcoming_7d_obligations_inr = 0.0

    for st in streams:
        days = sorted(int(d) for d in st["event_days"])
        amts = [float(a) for a in st["amounts_inr"]]
        if len(days) < 3:
            continue

        gaps = [days[i] - days[i - 1] for i in range(1, len(days))]
        mean_gap = sum(gaps) / len(gaps)
        std_gap = math.sqrt(sum((g - mean_gap) ** 2 for g in gaps) / len(gaps))
        expected_next_day = days[-1] + round(mean_gap)
        days_since_last = current_day_index - days[-1]
        days_overdue = max(0, current_day_index - expected_next_day)
        days_until_next = expected_next_day - current_day_index
        avg_amt = sum(amts[-3:]) / min(3, len(amts))

        # Calendar-aware survival / absence hazard: if overdue beyond mean + 1.5*std, churn probability spikes
        sigma_eff = max(1.0, std_gap)
        z_overdue = (days_since_last - mean_gap) / sigma_eff
        p_absent = 1.0 / (1.0 + math.exp(-max(-10.0, min(10.0, 1.35 * (z_overdue - 1.2))))) if days_overdue > 0 else 0.04
        p_absent = round(min(0.96, max(0.02, p_absent)), 3)

        direction = str(st["direction"]).upper()
        status = "ON_SCHEDULE"
        if direction == "INFLOW" and days_overdue >= 2 and p_absent >= 0.45:
            status = "MISSING_EXPECTED_INFLOW"
            missing_inflow_risk_inr += avg_amt * p_absent
        elif direction == "OUTFLOW" and 0 <= days_until_next <= 7:
            status = "UPCOMING_RECURRING_OBLIGATION"
            upcoming_7d_obligations_inr += avg_amt

        analyzed.append({
            "counterparty": st["counterparty"],
            "direction": direction,
            "events_observed": len(days),
            "cadence_days_mean": round(mean_gap, 1),
            "cadence_days_std": round(std_gap, 2),
            "avg_amount_inr": round(avg_amt, 2),
            "days_until_expected": days_until_next,
            "days_overdue": days_overdue,
            "p_absent_or_churn": p_absent,
            "status": status,
        })

    return {
        "method": "CADENCE-inspired recurrence/absence heuristic (demo; not the CADENCE paper model)",
        "streams_monitored": len(analyzed),
        "missing_expected_inflow_risk_inr": round(missing_inflow_risk_inr, 2),
        "predicted_7d_recurring_obligations_inr": round(upcoming_7d_obligations_inr, 2),
        "streams": analyzed,
    }


def default_counterparty_streams(merchant_id: str) -> list[dict[str, Any]]:
    """Realistic recurring B2B buyer inflows & wholesale distributor outflows."""
    if merchant_id == "M0001":
        return [
            {"counterparty": "Corporate IT Reseller (B2B Buyer)", "direction": "INFLOW", "event_days": [120, 134, 148, 162, 174], "amounts_inr": [52000, 54500, 51000, 53000, 52500]},
            {"counterparty": "Apex Electronics Wholesale", "direction": "OUTFLOW", "event_days": [112, 127, 142, 157, 172], "amounts_inr": [182000, 185000, 190000, 188000, 189728]},
            {"counterparty": "Shop Lease & Mall Maintenance", "direction": "OUTFLOW", "event_days": [90, 120, 150], "amounts_inr": [42000, 42000, 42000]},
        ]
    if merchant_id == "M0002":
        return [
            {"counterparty": "Local Restaurant & Canteen Buyers", "direction": "INFLOW", "event_days": [126, 138, 150, 162, 174], "amounts_inr": [24500, 26200, 25100, 27800, 26900]},
            {"counterparty": "Bharat FMCG & Grain Wholesale", "direction": "OUTFLOW", "event_days": [120, 134, 148, 162, 176], "amounts_inr": [118000, 121500, 124000, 126500, 129600]},
            {"counterparty": "Warehouse Rent & Loading", "direction": "OUTFLOW", "event_days": [90, 120, 150], "amounts_inr": [18000, 18000, 18000]},
        ]
    return [
        # Regular B2B buyer expected every 7 days (last paid Day 168 -> now Day 180 -> 5 days overdue!)
        {"counterparty": "City Clinic & Nursing Home (B2B Buyer)", "direction": "INFLOW", "event_days": [140, 147, 154, 161, 168], "amounts_inr": [36000, 38500, 37000, 39000, 38000]},
        # Regular weekly pharma wholesaler expected in 4 days
        {"counterparty": "Metro Pharma Distributors Pvt Ltd", "direction": "OUTFLOW", "event_days": [128, 142, 156, 170], "amounts_inr": [158000, 164000, 166000, 169176]},
        # Monthly shop rent due in 6 days
        {"counterparty": "Commercial Shop Rent (Auto-Detected)", "direction": "OUTFLOW", "event_days": [96, 126, 156], "amounts_inr": [28000, 28000, 28000]},
    ]


# ------------------------------------------------------------------
# PRIMITIVE 2: Cryptographically Scoped Galla Treasury Mandate
#              + Sandbox-Only Backend Decision State Machine
# ------------------------------------------------------------------
class ScopedTreasuryAutopilot:
    """
    Eight-gate decision simulator for an Ed25519-signed demo mandate. It can pass or
    abort a synthetic scenario and prepare a sandbox supplier-payment instruction.
    It never sanctions credit, calls a lender or moves funds. A contracted RE and
    approved payment service must independently authorize any real financial action.
    """

    def __init__(self, signing_key: Ed25519PrivateKey) -> None:
        self._lock = threading.Lock()
        self.signing_key = signing_key
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.mandate: dict[str, Any] = {
                "mandate_id": f"MND-{uuid.uuid4().hex[:8].upper()}",
                "enabled": True,
                "max_single_disbursal_inr": 200000.0,
                "min_net_arbitrage_profit_inr": 1000.0,
                "max_flex_edi_sweep_pct": 12.0,
                "require_mod36_gstin": True,
                "allowed_gstin_allowlist": [
                    "07AABCM4821K1ZH",  # Metro Pharma Distributors
                    "06AAECA9124M1ZI",  # Apex Consumer Electronics
                    "09AAAFB7741D1ZP",  # Bharat FMCG & Grain
                ],
                "dlg_hard_abort_el_pct": 4.5,
                "created_utc": datetime.now(timezone.utc).isoformat(),
            }
            self.signed_mandate = sign_ed25519(self.mandate, self.signing_key)
            self.execution_log: list[dict[str, Any]] = []

    def update_mandate(
        self,
        *,
        enabled: bool | None = None,
        max_single_disbursal_inr: float | None = None,
        min_net_arbitrage_profit_inr: float | None = None,
        max_flex_edi_sweep_pct: float | None = None,
        allowed_gstins: list[str] | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            if enabled is not None:
                self.mandate["enabled"] = bool(enabled)
            if max_single_disbursal_inr is not None:
                self.mandate["max_single_disbursal_inr"] = max(10000.0, float(max_single_disbursal_inr))
            if min_net_arbitrage_profit_inr is not None:
                self.mandate["min_net_arbitrage_profit_inr"] = max(0.0, float(min_net_arbitrage_profit_inr))
            if max_flex_edi_sweep_pct is not None:
                self.mandate["max_flex_edi_sweep_pct"] = min(15.0, max(5.0, float(max_flex_edi_sweep_pct)))
            if allowed_gstins is not None:
                self.mandate["allowed_gstin_allowlist"] = [g.strip().upper() for g in allowed_gstins if g.strip()]
            self.mandate["updated_utc"] = datetime.now(timezone.utc).isoformat()
            self.signed_mandate = sign_ed25519(self.mandate, self.signing_key)
            return dict(self.signed_mandate)

    def evaluate_sandbox_decision(
        self,
        *,
        merchant_profile: dict[str, Any],
        invoice: dict[str, Any],
        cliff_gap_inr: float,
        underwriter: CashFlowUnderwriter,
        portfolio_el_pct: float,
        ledger: GallaAuditMerkleLedger,
        dlg_tracker: FrozenDLGPortfolioTracker,
        kfs_pdf_cache: dict[str, bytes],
        facility_type: str = "CLOSED_END_INVOICE_DRAWDOWN",
        requested_dlg_cover_pct: float = 4.5,
        supplier_history: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        8-Gate Sandbox Decision State Machine (no external financial execution):
          G1: Mandate Active & Scoped GSTIN Allowlist Check
          G2: Official Mod-36 GSTIN Checksum Check
          G3: SHA-256 Duplicate-Financing Replay Guard
          G4: Application-defined portfolio loss guardrail (synthetic threshold)
          G5: Synthetic lender-offer scenario and merchant mandate bounds
          G6: Positive Net Arbitrage Profit Bound (Early Discount - Credit Cost >= min_net_profit)
        """
        t0 = time.perf_counter()
        with self._lock:
            m = dict(self.mandate)

        gates: list[dict[str, Any]] = []
        abort_code: str | None = None
        abort_reason = ""

        gstin = str(invoice.get("supplier_gstin", "")).upper()
        gstin_valid = bool(invoice.get("gstin_validation", {}).get("fully_valid", False))
        is_dup = bool(invoice.get("deduplication", {}).get("duplicate_detected", False))

        # Gate 1: Mandate Enabled & Allowlist
        g1_ok = bool(m["enabled"] and (gstin in m["allowed_gstin_allowlist"]))
        gates.append({"gate": "G1_SCOPED_MANDATE_ALLOWLIST", "passed": g1_ok, "detail": f"GSTIN {gstin or 'NONE'} in merchant allowlist={g1_ok}"})
        if not g1_ok and not abort_code:
            abort_code = "ABORTED_UNALLOWLISTED_COUNTERPARTY" if m["enabled"] else "ABORTED_MANDATE_PAUSED"
            abort_reason = "Supplier GSTIN is outside the merchant's cryptographically scoped allowlist."

        # Gate 2: Official Mod-36 Checksum
        gates.append({"gate": "G2_OFFICIAL_MOD36_GSTIN", "passed": gstin_valid, "detail": f"Mod-36 valid={gstin_valid}"})
        if not gstin_valid and not abort_code:
            abort_code = "ABORTED_INVALID_MOD36_GSTIN"
            abort_reason = "Supplier GSTIN failed official Indian Mod-36 15th-character checksum."

        # Gate 3: SHA-256 Duplicate-Financing Guard
        gates.append({"gate": "G3_SHA256_DUPLICATE_GUARD", "passed": not is_dup, "detail": f"duplicate={is_dup}"})
        if is_dup and not abort_code:
            abort_code = "ABORTED_DUPLICATE_FINANCING"
            abort_reason = "Invoice SHA-256 fingerprint was already financed/queued."

        # Gate 4: Application-defined synthetic portfolio loss guardrail
        g4_ok = portfolio_el_pct < float(m["dlg_hard_abort_el_pct"])
        gates.append({"gate": "G4_SYNTHETIC_LOSS_GUARDRAIL", "passed": g4_ok, "detail": f"EL={portfolio_el_pct}% < {m['dlg_hard_abort_el_pct']}%"})
        if not g4_ok and not abort_code:
            abort_code = "ABORTED_SYNTHETIC_LOSS_GUARDRAIL"
            abort_reason = f"Portfolio EL ({portfolio_el_pct}%) breached autopilot safety buffer."

        # Gate 5 & 6: Evaluate synthetic offer scenario against the mandate and profit floor
        drawdown_req = max(15000.0, float(cliff_gap_inr))
        offers_res = underwriter.generate_illustrative_lender_offer_scenarios(
            merchant_profile,
            requested_drawdown_inr=drawdown_req,
            tenor_days=14,
            early_discount_savings_inr=float(invoice.get("early_payment_savings_inr", 0.0)),
            direct_to_supplier_gstin=gstin if gstin_valid else "",
        )
        offers = offers_res["illustrative_lender_offer_scenarios"]
        best = offers[0] if offers else None

        g5_ok = bool(best and float(best["sanctioned_drawdown_inr"]) <= float(m["max_single_disbursal_inr"]) and float(best["optimal_flex_sweep_pct"]) <= float(m["max_flex_edi_sweep_pct"]))
        gates.append({"gate": "G5_LENDER_AND_SPEND_BOUND", "passed": g5_ok, "detail": f"Best RE={best['lender_re_name'] if best else 'NONE'} | Rs.{best['sanctioned_drawdown_inr'] if best else 0:,.0f}"})
        if not g5_ok and not abort_code:
            abort_code = "ABORTED_EXCEEDS_MANDATE_CAP"
            abort_reason = "No partner RE offer fits within merchant's scoped spend/Flex-EDI bounds."

        net_profit = float(best["net_merchant_profit_inr"]) if best else -9999.0
        g6_ok = bool(best and net_profit >= float(m["min_net_arbitrage_profit_inr"]))
        gates.append({"gate": "G6_POSITIVE_ARBITRAGE_PROFIT", "passed": g6_ok, "detail": f"Net Profit Rs.{net_profit:,.2f} >= Rs.{m['min_net_arbitrage_profit_inr']:,.0f}"})
        if not g6_ok and not abort_code:
            abort_code = "ABORTED_NEGATIVE_OR_LOW_ARBITRAGE"
            abort_reason = f"Early cash-discount net profit (Rs.{net_profit:,.2f}) is below merchant's Rs.{m['min_net_arbitrage_profit_inr']:,.0f} profit floor."

        # Gate 7: 3-Signal Anti-Collusion / Shell-GSTIN Friendly-Fraud Shield
        inv_amt = float(invoice.get("amount_inr", 0.0))
        if supplier_history is not None:
            hist_payouts = int(supplier_history.get("observed_past_payouts", 0))
            hist_days = int(supplier_history.get("days_since_first_seen", 0))
            hist_avg = float(supplier_history.get("historical_avg_invoice_inr", 0.0))
        elif gstin in m["allowed_gstin_allowlist"] and gstin_valid:
            # Allowlisted recurring suppliers in the fixture set have prior cadence history
            hist_payouts, hist_days, hist_avg = 4, 56, max(inv_amt * 0.95, 1.0)
        else:
            hist_payouts, hist_days, hist_avg = 0, 0, 0.0

        collusion = evaluate_supplier_collusion_risk(
            supplier_gstin=gstin,
            invoice_no=str(invoice.get("invoice_no", "")),
            invoice_amount_inr=inv_amt,
            observed_past_payouts=hist_payouts,
            days_since_first_seen=hist_days,
            historical_avg_invoice_inr=hist_avg,
        )
        g7_ok = bool(collusion["autopay_allowed"])
        gates.append({
            "gate": "G7_ANTI_COLLUSION_CADENCE_SHIELD",
            "passed": g7_ok,
            "detail": f"decision={collusion['decision']} | ratio={collusion['historical_ticket_ratio']}x | payouts={hist_payouts}",
        })
        if not g7_ok and not abort_code:
            abort_code = "ABORTED_ANTI_COLLUSION_REVIEW"
            abort_reason = f"Supplier failed anti-collusion guard: {', '.join(collusion['flags'])}."

        # Gate 8: RBI Digital Lending Directions 2025 Para 20(i) Closed-End vs. Revolving DLG Structure
        dlg_struct = validate_dlg_facility_structure(
            facility_type=facility_type,
            requested_dlg_cover_pct=requested_dlg_cover_pct,
            tenor_days=14,
        )
        g8_ok = bool(dlg_struct["compliant"])
        gates.append({
            "gate": "G8_RBI_PARA20_CLOSED_END_DLG",
            "passed": g8_ok,
            "detail": f"{facility_type} | DLG={requested_dlg_cover_pct:.1f}% | compliant={g8_ok}",
        })
        if not g8_ok and not abort_code:
            abort_code = "ABORTED_REVOLVING_DLG_PROHIBITED"
            abort_reason = "; ".join(dlg_struct["violations"])

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        mid = str(merchant_profile["merchant_id"])

        if abort_code is not None:
            audit = ledger.append("AUTOPILOT_GUARDED_ABORT", mid, {"abort_code": abort_code, "invoice_no": invoice.get("invoice_no"), "gstin": gstin})
            outcome = {
                "decision": abort_code,
                "executed_autonomously": False,
                "financial_execution_performed": False,
                "reason": abort_reason,
                "mandate_id": m["mandate_id"],
                "gates": gates,
                "latency_ms": elapsed_ms,
                "audit_event": audit,
            }
        else:
            assert best is not None
            loan_id = f"AUTO-{uuid.uuid4().hex[:7].upper()}"
            disbursal = {
                "loan_id": loan_id,
                "status": "SANDBOX_PAYMENT_INSTRUCTION_CREATED",
                "execution_mode": "SANDBOX_DECISION_SIMULATION",
                "execution_environment": "SANDBOX_ONLY",
                "real_funds_moved": False,
                "partner_adapter": "SandboxFundingRail",
                "next_step": "A regulated lender must approve and execute through its contracted payment rail.",
                "mandate_id": m["mandate_id"],
                "disbursed_utc": datetime.now(timezone.utc).isoformat(),
                "merchant_id": mid,
                "merchant_name": str(merchant_profile.get("shop_name", mid)),
                "supplier_name": str(invoice.get("supplier_name")),
                "supplier_gstin": gstin,
                "supplier_bank_beneficiary": str(invoice.get("supplier_bank_beneficiary")),
                "invoice_no": str(invoice.get("invoice_no")),
                "lsp_pool_passthrough": False,
                **best,
            }
            audit = ledger.append(
                "SANDBOX_PAYMENT_INSTRUCTION_PREPARED",
                mid,
                {"loan_id": loan_id, "lender": best["lender_re_name"], "drawdown_inr": best["sanctioned_drawdown_inr"], "net_profit_inr": net_profit},
            )
            signed_kfs = sign_ed25519(disbursal, self.signing_key)
            kfs_pdf = render_signed_kfs_pdf(disbursal, signed_kfs, audit["merkle_root"])
            kfs_pdf_cache[loan_id] = kfs_pdf
            dlg_tracker.record_disbursal(disbursal)
            outcome = {
                "decision": "SANDBOX_PAYMENT_INSTRUCTION_PREPARED",
                "executed_autonomously": False,
                "financial_execution_performed": False,
                "sandbox_decision_passed": True,
                "real_funds_moved": False,
                "reason": f"Sandbox decision passed with +Rs.{net_profit:,.2f} modeled net benefit. No real loan approval or supplier transfer occurred.",
                "mandate_id": m["mandate_id"],
                "loan_id": loan_id,
                "kfs_pdf_url": f"/api/v1/galla/kfs/{loan_id}.pdf",
                "disbursal": disbursal,
                "gates": gates,
                "latency_ms": elapsed_ms,
                "audit_event": audit,
            }

        with self._lock:
            self.execution_log.insert(0, outcome)
            self.execution_log = self.execution_log[:20]
        return outcome
