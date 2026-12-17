"""Strict importer for merchant-entered open-invoice ledgers.

Imported rows are merchant-provided evidence, not independently verified debts.
They never update payment truth or baseline cash. Payment receipt must be confirmed
through an authorised transaction/settlement record.
"""
from __future__ import annotations

import hashlib
import io
import math
from datetime import date, datetime
from zoneinfo import ZoneInfo
from typing import Any

import pandas as pd

REQUIRED_COLUMNS = {"buyer_name", "invoice_no", "due_date", "amount_inr"}
ALLOWED_STATUSES = {"OPEN", "PART_PAID", "PAID", "DISPUTED"}
MAX_UPLOAD_BYTES = 2 * 1024 * 1024
MAX_ROWS = 5000


def parse_receivable_ledger_csv(raw: bytes, *, today: date | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not isinstance(raw, (bytes, bytearray)) or not raw:
        raise ValueError("Receivables CSV is empty.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("Receivables CSV exceeds the 2 MB prototype limit.")
    try:
        frame = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False)
    except Exception as exc:
        raise ValueError("Receivables CSV could not be read. Export it as UTF-8 CSV and retry.") from exc
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise ValueError(f"Receivables CSV is missing required columns: {sorted(missing)}")
    if len(frame) == 0:
        raise ValueError("Receivables CSV contains no invoice rows.")
    if len(frame) > MAX_ROWS:
        raise ValueError(f"Receivables CSV exceeds {MAX_ROWS:,} invoice rows.")

    reference_day = today or datetime.now(ZoneInfo("Asia/Kolkata")).date()
    output: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for index, row in frame.iterrows():
        line = int(index) + 2
        buyer = str(row.get("buyer_name", "")).strip()
        invoice = str(row.get("invoice_no", "")).strip()
        due_text = str(row.get("due_date", "")).strip()
        if not buyer or not invoice or not due_text:
            raise ValueError(f"Row {line}: buyer_name, invoice_no and due_date are required.")
        try:
            due = date.fromisoformat(due_text[:10])
        except ValueError as exc:
            raise ValueError(f"Row {line}: due_date must use YYYY-MM-DD format.") from exc
        invoice_date_text = str(row.get("invoice_date", "")).strip()
        invoice_date = None
        if invoice_date_text:
            try:
                invoice_date = date.fromisoformat(invoice_date_text[:10])
            except ValueError as exc:
                raise ValueError(f"Row {line}: invoice_date must use YYYY-MM-DD format.") from exc
            if invoice_date > due:
                raise ValueError(f"Row {line}: invoice_date cannot be after due_date.")

        try:
            amount = float(str(row.get("amount_inr", "")).replace(",", "").strip())
            paid_text = str(row.get("paid_amount_inr", "0")).replace(",", "").strip() or "0"
            paid = float(paid_text)
        except ValueError as exc:
            raise ValueError(f"Row {line}: amount_inr and paid_amount_inr must be numeric.") from exc
        if not math.isfinite(amount) or not math.isfinite(paid) or amount <= 0 or paid < 0 or paid > amount:
            raise ValueError(f"Row {line}: require finite amount > 0 and 0 <= paid_amount_inr <= amount_inr.")

        status = str(row.get("status", "OPEN")).strip().upper() or "OPEN"
        if status not in ALLOWED_STATUSES:
            raise ValueError(f"Row {line}: status must be one of {sorted(ALLOWED_STATUSES)}.")
        if status == "PAID" and paid < amount:
            paid = amount
        elif status in {"OPEN", "PART_PAID"}:
            status = "PAID" if paid >= amount else ("PART_PAID" if paid > 0 else "OPEN")
        outstanding = round(max(0.0, amount - paid), 2)
        if status in {"PAID", "DISPUTED"}:
            outstanding = 0.0

        key = (buyer.casefold(), invoice.casefold())
        if key in seen:
            raise ValueError(f"Row {line}: duplicate buyer_name + invoice_no combination ({buyer} / {invoice}).")
        seen.add(key)
        days_overdue = max(0, (reference_day - due).days)
        output.append({
            "buyer_name": buyer[:160],
            "invoice_no": invoice[:100],
            "invoice_date": invoice_date.isoformat() if invoice_date else None,
            "due_date": due.isoformat(),
            "amount_inr": round(amount, 2),
            "paid_amount_inr": round(paid, 2),
            "outstanding_inr": outstanding,
            "status": status,
            "days_overdue": days_overdue,
            "is_overdue": bool(due < reference_day and outstanding > 0 and status in {"OPEN", "PART_PAID"}),
            "source": "MERCHANT_UPLOADED_RECEIVABLE_LEDGER",
            "verification_status": "MERCHANT_PROVIDED_UNVERIFIED",
        })

    digest = hashlib.sha256(bytes(raw)).hexdigest()
    open_items = [item for item in output if item["outstanding_inr"] > 0 and item["status"] in {"OPEN", "PART_PAID"}]
    overdue_items = [item for item in open_items if item["is_overdue"]]
    summary = {
        "source_file_sha256": digest,
        "rows_received": len(output),
        "open_invoice_count": len(open_items),
        "overdue_invoice_count": len(overdue_items),
        "overdue_outstanding_inr": round(sum(x["outstanding_inr"] for x in overdue_items), 2),
        "open_outstanding_inr": round(sum(x["outstanding_inr"] for x in open_items), 2),
        "as_of_date": reference_day.isoformat(),
        "verification_status": "MERCHANT_PROVIDED_UNVERIFIED",
    }
    return output, summary
