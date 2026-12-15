"""Generate real Indian GST Invoice PDFs (with valid Mod-36 GSTINs) & Merchant CSVs."""
from __future__ import annotations

import io
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.cashflow_forecaster import generate_merchant_panel
from app.invoice_parser import compute_gstin_checksum_char, validate_gstin


def valid_gstin(prefix14: str) -> str:
    g = prefix14.upper() + compute_gstin_checksum_char(prefix14)
    assert validate_gstin(g)["fully_valid"], f"Generated invalid GSTIN: {g}"
    return g


def create_gst_invoice_pdf(
    out_path: Path,
    supplier_name: str,
    gstin_prefix14: str,
    invoice_no: str,
    inv_date: str,
    due_date: str,
    buyer_name: str,
    items: list[tuple[str, int, float]],
    discount_clause: str,
    bank_acct: str,
) -> str:
    gstin = valid_gstin(gstin_prefix14)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm)
    styles = getSampleStyleSheet()
    story = [
        Paragraph("TAX INVOICE (GST COMPLIANT WHOLESALE SUPPLY)", styles["Heading1"]),
        Paragraph(f"Supplier: {supplier_name}", styles["Normal"]),
        Paragraph(f"Supplier GSTIN: {gstin}", styles["Normal"]),
        Paragraph(f"Supplier Bank Account: {bank_acct}", styles["Normal"]),
        Spacer(1, 6),
        Paragraph(f"Invoice No: {invoice_no} | Invoice Date: {inv_date} | Due Date: {due_date}", styles["Normal"]),
        Paragraph(f"Billed To: {buyer_name}", styles["Normal"]),
        Spacer(1, 10),
    ]
    rows = [["Item Description", "Qty", "Rate (INR)", "Amount (INR)"]]
    subtotal = 0.0
    for desc, qty, rate in items:
        amt = qty * rate
        subtotal += amt
        rows.append([desc, str(qty), f"{rate:,.2f}", f"{amt:,.2f}"])
    gst = round(subtotal * 0.12, 2)
    grand = round(subtotal + gst, 2)
    rows.append(["GST @ 12%", "", "", f"{gst:,.2f}"])
    rows.append(["Grand Total", "", "", f"INR {grand:,.2f}"])
    tbl = Table(rows, colWidths=[85 * mm, 20 * mm, 35 * mm, 38 * mm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#002970")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
    ]))
    story.append(tbl)
    story.append(Spacer(1, 10))
    story.append(Paragraph(f"Grand Total: INR {grand:,.2f}", styles["Heading3"]))
    story.append(Paragraph(f"Payment Terms: {discount_clause}", styles["Normal"]))
    doc.build(story)
    out_path.write_bytes(buf.getvalue())
    return gstin


def main() -> None:
    fix = ROOT / "fixtures"
    fix.mkdir(parents=True, exist_ok=True)

    g1 = create_gst_invoice_pdf(
        fix / "01_metro_pharma_gst_invoice.pdf",
        supplier_name="Metro Pharma Distributors Pvt Ltd",
        gstin_prefix14="07AABCM4821K1Z",
        invoice_no="MPD-2026-8841",
        inv_date="2026-12-15",
        due_date="2026-12-19",
        buyer_name="Sharma Medicos (Paytm Soundbox Merchant)",
        items=[("Augmentin 625 Duo Strips (Box of 100)", 45, 1650.0), ("Insulin Glargine Cold-Chain Cartridges", 60, 1280.0)],
        discount_clause="2.0% early-payment cash discount if paid within 4 days (Direct NEFT/RTGS to verified supplier).",
        bank_acct="HDFC0000240 / 50200088419201",
    )
    g2 = create_gst_invoice_pdf(
        fix / "02_apex_electronics_gst_invoice.pdf",
        supplier_name="Apex Consumer Electronics Wholesale LLP",
        gstin_prefix14="06AAECA9124M1Z",
        invoice_no="ACE-2026-3109",
        inv_date="2026-12-15",
        due_date="2026-12-20",
        buyer_name="Bansal Digital & Mobile Gallery (Paytm EDC Merchant)",
        items=[("5G Smartphone Inventory Lot (12 Units)", 12, 11200.0), ("Fast-Charge Accessories Carton", 25, 1400.0)],
        discount_clause="1.8% early-payment cash discount if paid within 5 days.",
        bank_acct="ICIC0000031 / 003105019942",
    )
    g3 = create_gst_invoice_pdf(
        fix / "03_bharat_kirana_wholesale_invoice.pdf",
        supplier_name="Bharat FMCG & Grain Distributors",
        gstin_prefix14="09AAAFB7741D1Z",
        invoice_no="BFG-2026-5520",
        inv_date="2026-12-15",
        due_date="2026-12-18",
        buyer_name="Gupta Kirana & Provision Store",
        items=[("Refined Oil 15L Tins", 30, 2150.0), ("Basmati Rice 25kg Sacks", 25, 2200.0)],
        discount_clause="2.5% early-payment cash discount if paid within 3 days.",
        bank_acct="SBIN0004120 / 39812044109",
    )

    panel_df, _ = generate_merchant_panel(n_merchants=10, n_days=180, seed=42)
    for mid, fname in [
        ("M0000", "merchant_01_sharma_medicos.csv"),
        ("M0001", "merchant_02_bansal_electronics.csv"),
        ("M0002", "merchant_03_gupta_kirana.csv"),
    ]:
        panel_df[panel_df["merchant_id"] == mid][["txn_date", "settlement_inr", "p2m_share", "avg_ticket_inr", "refund_rate", "seg_idx"]].to_csv(
            fix / fname, index=False
        )

    # Also generate an 18-day Cold-Start custom shop CSV for live judge upload testing!
    rng = np.random.default_rng(99)
    start = date(2026, 11, 27)
    rows = []
    for i in range(18):
        d = start + timedelta(days=i)
        amt = round(float(rng.normal(22500.0, 3200.0)), 2)
        rows.append({"txn_date": d.isoformat(), "settlement_inr": max(4500.0, amt), "p2m_share": 0.78, "avg_ticket_inr": 1450.0, "refund_rate": 0.015})
    pd.DataFrame(rows).to_csv(fix / "merchant_04_coldstart_18day_sample.csv", index=False)

    print(f"Generated 3 Mod-36 GSTIN PDFs ({g1}, {g2}, {g3}) + 4 Merchant CSVs cleanly.")


if __name__ == "__main__":
    main()
