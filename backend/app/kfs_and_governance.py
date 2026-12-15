"""
Prototype governance and cryptographic evidence layer:
  1. SQLite WAL hash-chain and Merkle proof demonstration.
  2. Ed25519-signed illustrative KFS data preview, not a lender-issued statutory KFS.
  3. Simulated DLG tracker and monthly disclosure example.
  4. Consent and optional-document erasure demonstration; not a full DPDP compliance system.
"""
from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from PIL import Image, ImageDraw
from reportlab.graphics.barcode import qrencoder
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

GENESIS_HASH = hashlib.sha256(b"PAYTM_GALLA_V3_GENESIS_WAL_LEDGER").hexdigest()


def _hash_pair(left: str, right: str) -> str:
    return hashlib.sha256(f"NODE|{left}|{right}".encode("utf-8")).hexdigest()


def build_merkle_tree(leaves: list[str]) -> list[list[str]]:
    if not leaves:
        return [[hashlib.sha256(b"EMPTY_GALLA_LEDGER").hexdigest()]]
    levels: list[list[str]] = [list(leaves)]
    curr = list(leaves)
    while len(curr) > 1:
        nxt: list[str] = []
        for i in range(0, len(curr), 2):
            l = curr[i]
            r = curr[i + 1] if i + 1 < len(curr) else l
            nxt.append(_hash_pair(l, r))
        levels.append(nxt)
        curr = nxt
    return levels


def verify_merkle_proof(leaf_hash: str, proof_path: list[dict[str, str]], expected_root: str) -> bool:
    curr = leaf_hash
    for step in proof_path:
        curr = _hash_pair(step["hash"], curr) if step["position"] == "left" else _hash_pair(curr, step["hash"])
    return curr == expected_root


def _qr_png_bytes(payload: str, box_size: int = 4, border: int = 2) -> bytes:
    code = qrencoder.QRCode(None, qrencoder.QRErrorCorrectLevel.M)
    code.addData(payload)
    code.make()
    mods = code.modules
    rows, cols = len(mods), len(mods[0])
    img = Image.new("RGB", ((cols + 2 * border) * box_size, (rows + 2 * border) * box_size), "white")
    draw = ImageDraw.Draw(img)
    for r, row in enumerate(mods):
        for c, dark in enumerate(row):
            if dark:
                x0, y0 = (c + border) * box_size, (r + border) * box_size
                draw.rectangle([x0, y0, x0 + box_size - 1, y0 + box_size - 1], fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def sign_ed25519(payload: dict[str, Any], private_key: Ed25519PrivateKey) -> dict[str, Any]:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    pub_hex = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw, format=serialization.PublicFormat.Raw
    ).hex()
    return {
        "payload": payload,
        "payload_sha256": hashlib.sha256(canonical).hexdigest(),
        "signature_hex": private_key.sign(canonical).hex(),
        "public_key_hex": pub_hex,
        "signature_algorithm": "Ed25519",
    }


def verify_ed25519(bundle: dict[str, Any]) -> bool:
    try:
        canonical = json.dumps(bundle["payload"], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        pub = Ed25519PublicKey.from_public_bytes(bytes.fromhex(bundle["public_key_hex"]))
        pub.verify(bytes.fromhex(bundle["signature_hex"]), canonical)
        return True
    except Exception:
        return False


class GallaAuditMerkleLedger:
    """Thread-safe SQLite WAL SHA-256 Hash Chain + Binary Merkle Tree."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0, isolation_level=None)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn

    def _init_db(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS galla_ledger (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        created_utc TEXT NOT NULL,
                        event_type TEXT NOT NULL,
                        merchant_id TEXT NOT NULL,
                        payload_json TEXT NOT NULL,
                        prev_hash TEXT NOT NULL,
                        curr_hash TEXT NOT NULL
                    );
                    """
                )
                conn.execute("COMMIT;")
            finally:
                conn.close()

    def reset(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute("DELETE FROM galla_ledger;")
                conn.execute("DELETE FROM sqlite_sequence WHERE name='galla_ledger';")
                conn.execute("COMMIT;")
            finally:
                conn.close()

    @staticmethod
    def _row_hash(prev_hash: str, utc: str, ev: str, mid: str, pj: str) -> str:
        return hashlib.sha256(f"{prev_hash}|{utc}|{ev}|{mid}|{pj}".encode("utf-8")).hexdigest()

    def append(self, event_type: str, merchant_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        utc = datetime.now(timezone.utc).isoformat()
        pj = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                row = conn.execute("SELECT curr_hash FROM galla_ledger ORDER BY id DESC LIMIT 1;").fetchone()
                prev = row[0] if row else GENESIS_HASH
                curr = self._row_hash(prev, utc, event_type, merchant_id, pj)
                cur = conn.execute(
                    "INSERT INTO galla_ledger (created_utc, event_type, merchant_id, payload_json, prev_hash, curr_hash) VALUES (?, ?, ?, ?, ?, ?);",
                    (utc, event_type, merchant_id, pj, prev, curr),
                )
                ev_id = int(cur.lastrowid)
                leaves = [r[0] for r in conn.execute("SELECT curr_hash FROM galla_ledger ORDER BY id ASC;").fetchall()]
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()
        levels = build_merkle_tree(leaves)
        return {"event_id": ev_id, "curr_hash": curr, "merkle_root": levels[-1][0], "total_events": len(leaves)}

    def count(self) -> int:
        with self._lock:
            conn = self._connect()
            try:
                return int(conn.execute("SELECT COUNT(*) FROM galla_ledger;").fetchone()[0])
            finally:
                conn.close()

    def recent(self, limit: int = 12) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT id, created_utc, event_type, merchant_id, payload_json, curr_hash FROM galla_ledger ORDER BY id DESC LIMIT ?;",
                    (int(limit),),
                ).fetchall()
            finally:
                conn.close()
        return [
            {"event_id": r[0], "created_utc": r[1], "event_type": r[2], "merchant_id": r[3], "payload": json.loads(r[4]), "curr_hash": r[5]}
            for r in rows
        ]

    def get_merkle_proof(self, event_id: int) -> dict[str, Any]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute("SELECT id, curr_hash FROM galla_ledger ORDER BY id ASC;").fetchall()
            finally:
                conn.close()
        ids = [r[0] for r in rows]
        leaves = [r[1] for r in rows]
        if event_id not in ids:
            raise ValueError(f"Event {event_id} not found")
        idx = ids.index(event_id)
        levels = build_merkle_tree(leaves)
        proof: list[dict[str, str]] = []
        pos = idx
        for lvl in levels[:-1]:
            if pos % 2 == 0:
                sib = pos + 1 if pos + 1 < len(lvl) else pos
                proof.append({"position": "right", "hash": lvl[sib]})
            else:
                proof.append({"position": "left", "hash": lvl[pos - 1]})
            pos //= 2
        return {
            "event_id": event_id,
            "leaf_index": idx,
            "leaf_hash": leaves[idx],
            "merkle_root": levels[-1][0],
            "total_leaves": len(leaves),
            "proof_path": proof,
        }

    def verify_integrity(self) -> dict[str, Any]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(
                    "SELECT id, created_utc, event_type, merchant_id, payload_json, prev_hash, curr_hash FROM galla_ledger ORDER BY id ASC;"
                ).fetchall()
            finally:
                conn.close()
        exp_prev = GENESIS_HASH
        leaves: list[str] = []
        for r in rows:
            ev_id, utc, ev, mid, pj, prev_h, curr_h = r
            if prev_h != exp_prev or self._row_hash(prev_h, utc, ev, mid, pj) != curr_h:
                return {"valid": False, "broken_at_event_id": ev_id, "total_events": len(rows)}
            exp_prev = curr_h
            leaves.append(curr_h)
        levels = build_merkle_tree(leaves)
        return {"valid": True, "total_events": len(rows), "merkle_root": levels[-1][0], "tree_depth": len(levels)}


class FrozenDLGPortfolioTracker:
    """
    Synthetic DLG portfolio arithmetic for UI demonstration only. It is not connected
    to a regulated entity's DLG book, CIMS/DLA registration or monthly disclosures.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.dlg_set_id = "DEMO-PORTFOLIO-SCENARIO-01"
            self.earmarked_pool_inr = 40_00_00_000.0  # synthetic scenario input: Rs. 40 Cr
            self.baseline_disbursed_inr = 12_40_00_000.0  # synthetic scenario input: Rs. 12.40 Cr
            self.active_disbursals: dict[str, dict[str, Any]] = {}

    def record_disbursal(self, disbursal: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            lid = disbursal["loan_id"]
            self.active_disbursals[lid] = disbursal
            return dict(disbursal)

    def mark_cooling_off_exit(self, loan_id: str, exit_calc: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if loan_id not in self.active_disbursals:
                raise ValueError(f"Loan ID {loan_id} not found")
            self.active_disbursals[loan_id]["status"] = "EXITED_COOLING_OFF_ZERO_PENALTY"
            self.active_disbursals[loan_id]["cooling_off_exit"] = exit_calc
            return dict(self.active_disbursals[loan_id])

    def snapshot(self, portfolio_expected_loss_pct: float) -> dict[str, Any]:
        with self._lock:
            sample_active = sum(
                float(d["sanctioned_drawdown_inr"])
                for d in self.active_disbursals.values()
                if d.get("status") == "DISBURSED_DIRECT_TO_SUPPLIER"
            )
            total_disbursed = self.baseline_disbursed_inr + sample_active
            max_dlg_cover_5pct = round(total_disbursed * 0.05, 2)
            projected_loss_inr = round(total_disbursed * (portfolio_expected_loss_pct / 100.0), 2)
            return {
                "dlg_set_id": self.dlg_set_id,
                "simulation_only": True,
                "portfolio_scope": "SYNTHETIC_DEMO_DATA",
                "live_re_portfolio_connected": False,
                "policy_reference_note": "Illustrative arithmetic only; RE policy and regulatory reporting have not been implemented or certified.",
                "earmarked_frozen_pool_inr": self.earmarked_pool_inr,
                "total_disbursed_inr": round(total_disbursed, 2),
                "scenario_max_cover_assumption_5pct_inr": max_dlg_cover_5pct,
                "projected_expected_loss_inr": projected_loss_inr,
                "portfolio_expected_loss_pct": round(portfolio_expected_loss_pct, 2),
                "scenario_cover_minus_expected_loss_inr": round(max_dlg_cover_5pct - projected_loss_inr, 2),
                "cims_dla_registered": False,
                "recent_disbursals": list(self.active_disbursals.values())[::-1][:10],
            }


class GallaDPDPConsentVault:
    """In-memory consent UX simulation; no real source-file storage or erasure is wired."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            now = datetime.now(timezone.utc).isoformat()
            self.consents = {
                "soundbox_settlement_underwriting": {
                    "label": "Use merchant-authorized settlement history for cash-flow underwriting",
                    "granted": False,
                    "receipt_id": f"DPDP-{uuid.uuid4().hex[:8].upper()}",
                    "updated_utc": now,
                },
                "gst_invoice_pdf_extraction": {
                    "label": "Parse Uploaded Wholesale GST Invoice PDFs for Cash-Cliff Detection",
                    "granted": False,
                    "receipt_id": f"DPDP-{uuid.uuid4().hex[:8].upper()}",
                    "updated_utc": now,
                },
                "multi_lender_kfs_matching": {
                    "label": "Share pseudonymized cash-flow risk tier with a contracted RE (subject to approval)",
                    "granted": False,
                    "receipt_id": f"DPDP-{uuid.uuid4().hex[:8].upper()}",
                    "updated_utc": now,
                },
            }
            self.simulated_ephemeral_fixture_items = 3
            self.last_erasure_utc: str | None = None

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "data_localization_region": "NOT_CONFIGURED_LOCAL_DEMO",
                "consents": json.loads(json.dumps(self.consents)),
                "storage_tiers": {
                    "raw_upload_storage": "NO_PERSISTENT_RAW_UPLOAD_STORE_CONFIGURED",
                    "simulated_ephemeral_fixture_items": self.simulated_ephemeral_fixture_items,
                    "statutory_records": "NO_STATUTORY_RECORDS_CREATED_BY_THIS_DEMO",
                },
                "last_erasure_preview_utc": self.last_erasure_utc,
                "operation_scope": "IN_MEMORY_SIMULATION_ONLY",
            }

    def update(self, scope: str, granted: bool) -> dict[str, Any]:
        with self._lock:
            if scope not in self.consents:
                raise ValueError(f"Unknown scope: {scope}")
            self.consents[scope]["granted"] = bool(granted)
            self.consents[scope]["receipt_id"] = f"DPDP-{uuid.uuid4().hex[:8].upper()}"
            self.consents[scope]["updated_utc"] = datetime.now(timezone.utc).isoformat()
        return self.snapshot()

    def preview_optional_fixture_erasure(self) -> dict[str, Any]:
        """Clear only the demo fixture counter; no uploaded files exist in this vault."""
        with self._lock:
            self.simulated_ephemeral_fixture_items = 0
            self.last_erasure_utc = datetime.now(timezone.utc).isoformat()
        result = self.snapshot()
        result["operation_status"] = "SIMULATION_ONLY_NO_FILES_DELETED"
        return result


def render_signed_kfs_pdf(disbursal: dict[str, Any], signed_bundle: dict[str, Any], merkle_root: str) -> bytes:
    """Generate an illustrative, Ed25519-signed KFS data preview, not a lender-issued KFS."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=13 * mm, bottomMargin=13 * mm)
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#002970")
    slate = colors.HexColor("#F5F7FA")
    border = colors.HexColor("#CBD5E1")

    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=13, textColor=navy, spaceAfter=3)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=9.5, textColor=navy, spaceBefore=8, spaceAfter=3)
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=8.3, leading=11.8, textColor=colors.HexColor("#102A43"))
    mono = ParagraphStyle("Mono", parent=styles["Code"], fontSize=7.2, leading=9.8, textColor=colors.HexColor("#102A43"))

    story: list[Any] = [
        Paragraph("ILLUSTRATIVE KFS DATA PREVIEW - NOT A LENDER-ISSUED KFS", h1),
        Paragraph("Prototype disclosure layout only. No regulated entity has approved this credit, verified these terms, or issued this document.", body),
        Spacer(1, 6),
    ]

    rows = [
        ["Illustrative Disclosure Field", "Sample Scenario Value"],
        ["Sandbox Reference ID / Date (UTC)", f"{disbursal['loan_id']} | {str(disbursal.get('disbursed_utc') or disbursal.get('created_utc') or datetime.now(timezone.utc).isoformat())[:19]}Z"],
        ["Sample Lender Label (Not a Contracted RE)", str(disbursal["lender_re_name"])],
        ["Borrower Storefront", f"{disbursal['merchant_name']} ({disbursal['merchant_id']})"],
        ["Proposed End-Use Beneficiary (Not Verified)", f"{disbursal['supplier_name']} | GSTIN: {disbursal['supplier_gstin']}"],
        ["Supplier Bank Detail (Unverified Sample Input)", str(disbursal["supplier_bank_beneficiary"])],
        ["Illustrative Drawdown Amount (Not Sanctioned)", f"INR {disbursal['sanctioned_drawdown_inr']:,.2f}"],
        ["Sample Tenor / Sweep Assumption", f"{disbursal['tenor_days']} days | {disbursal['optimal_flex_sweep_pct']}% of hypothetical daily collections (0% slow-day scenario)"],
        ["Interest Rate (p.a.) / Processing Fee", f"{disbursal['interest_rate_pa_pct']}% p.a. | INR {disbursal['processing_fee_inr']:,.2f}"],
        ["Illustrative Interest / Annualized Cost", f"INR {disbursal['interest_cost_inr']:,.2f} | {disbursal['kfs_all_in_apr_pct']}% sample APR"],
        ["Early-Pay Cash Discount / Net Profit", f"INR {disbursal['early_discount_savings_inr']:,.2f} / Net: INR {disbursal['net_merchant_profit_inr']:,.2f}"],
        ["Illustrative Cooling-Off Assumption", f"{disbursal['cooling_off_period_days']} days; final duration, fee treatment and exit terms must be set by the regulated lender"],
        ["Grievance Redressal", "Not configured. The contracted regulated entity must supply its verified grievance contacts and applicable escalation process."],
    ]
    tbl = Table(rows, colWidths=[66 * mm, 114 * mm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.0),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, slate]),
        ("GRID", (0, 0), (-1, -1), 0.5, border),
        ("PADDING", (0, 0), (-1, -1), 4.2),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 8))
    story.append(Paragraph("CRYPTOGRAPHIC AUDIT &amp; INTEGRITY PROOF (ED25519 + SQLITE WAL MERKLE ROOT)", h2))
    story.append(Paragraph(f"Canonical KFS SHA-256: {signed_bundle['payload_sha256']}", mono))
    story.append(Paragraph(f"Ed25519 Public Key:    {signed_bundle['public_key_hex']}", mono))
    story.append(Paragraph(f"Ed25519 Signature:     {signed_bundle['signature_hex'][:68]}...", mono))
    story.append(Paragraph(f"SQLite WAL Merkle Root:{merkle_root}", mono))
    story.append(Spacer(1, 6))

    qr_bytes = _qr_png_bytes(f"GALLA-KFS|{disbursal['loan_id']}|SHA256:{signed_bundle['payload_sha256'][:20]}|MERKLE:{merkle_root[:20]}")
    story.append(RLImage(io.BytesIO(qr_bytes), width=28 * mm, height=28 * mm))
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Sandbox status:</b> No loan has been sanctioned and no funds have moved. The Ed25519 signature authenticates this prototype's generated payload only; it is not a regulated lender's signature. A contracted regulated entity must independently verify the borrower and beneficiary, approve the facility, issue the statutory KFS, set the applicable cooling-off policy, and execute any permitted disbursal directly to the verified end beneficiary. This preview is not a credit offer or evidence of Paytm, bank, lender or RBIH integration.", body))

    doc.build(story)
    return buf.getvalue()
