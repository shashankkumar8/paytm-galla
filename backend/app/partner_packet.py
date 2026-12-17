"""Generate a transparent, source-labelled merchant cashflow readiness brief.

This is a preparation artifact for a future regulated-lender conversation. It is
not a credit application, lender offer, sanction, statutory KFS or disbursal order.
"""
from __future__ import annotations

from io import BytesIO
from xml.sax.saxutils import escape
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _inr(value: Any) -> str:
    try:
        amount = float(value or 0)
    except (TypeError, ValueError):
        amount = 0.0
    return "INR " + format(amount, ",.0f")


def render_partner_readiness_pdf(plan: dict[str, Any]) -> bytes:
    """Return a compact PDF with forecast, assumptions, data quality and boundaries."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=17 * mm, leftMargin=17 * mm,
        topMargin=15 * mm, bottomMargin=15 * mm,
        title="Galla Merchant Cashflow Readiness Brief",
        author="Galla student-built prototype",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="GallaTitle", parent=styles["Title"], fontName="Helvetica-Bold",
        fontSize=20, leading=24, textColor=colors.HexColor("#15345B"), alignment=TA_LEFT,
        spaceAfter=4,
    ))
    styles.add(ParagraphStyle(
        name="GallaSmall", parent=styles["BodyText"], fontSize=8, leading=11,
        textColor=colors.HexColor("#53657A"),
    ))
    styles.add(ParagraphStyle(
        name="GallaSection", parent=styles["Heading2"], fontSize=11, leading=14,
        textColor=colors.HexColor("#15345B"), spaceBefore=10, spaceAfter=5,
    ))
    styles.add(ParagraphStyle(
        name="GallaBody", parent=styles["BodyText"], fontSize=9, leading=13,
        textColor=colors.HexColor("#24364B"),
    ))
    merchant = plan.get("merchant", {})
    baseline = plan.get("baseline", {})
    recovery = plan.get("recovery_scenario", {})
    quality = plan.get("data_quality", {})
    receivables = plan.get("receivables", {})
    obligations = plan.get("upcoming_obligations", {})
    inputs = plan.get("inputs", {})
    recommendation = plan.get("recommendation", {})

    story: list[Any] = [
        Paragraph("GALLA | MERCHANT CASHFLOW READINESS", styles["GallaTitle"]),
        Paragraph("A source-labelled planning brief for merchant review and potential regulated-lender discussion.", styles["GallaSmall"]),
        Spacer(1, 5 * mm),
    ]

    profile_rows = [
        ["Merchant", escape(str(merchant.get("shop_name", "Merchant")))],
        ["Merchant reference", escape(str(merchant.get("merchant_id", "Not available")))],
        ["Segment / city", escape(f"{merchant.get('segment', 'Unknown')} / {merchant.get('city', 'Not provided')}")],
        ["Data source", escape(str(inputs.get("source_mode", "UNKNOWN")))],
        ["Opening cash", _inr(inputs.get("opening_cash_inr", 0)) + (" (merchant-entered)" if inputs.get("opening_cash_provided") else " (not provided; treat as unknown)")],
        ["Minimum reserve assumption", _inr(inputs.get("minimum_cash_buffer_inr", 0))],
        ["Generated model horizon", "14 days"],
    ]
    profile_table = Table(profile_rows, colWidths=[43 * mm, 125 * mm])
    profile_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EEF4FA")),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#24364B")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8E1EA")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([Paragraph("Merchant and planning inputs", styles["GallaSection"]), profile_table])

    summary_rows = [
        ["Planning output", "Value"],
        ["Safe to spend today", _inr(baseline.get("safe_to_spend_today_inr", 0)) if inputs.get("opening_cash_provided") else "Not available: opening cash missing"],
        ["Cautious-path cash gap", _inr(baseline.get("working_capital_gap_inr", 0)) if inputs.get("opening_cash_provided") else "Not available: opening cash missing"],
        ["Projected cash cliff", escape(str(baseline.get("cliff_date") or "None detected"))],
        ["Minimum P10 balance", _inr(baseline.get("minimum_p10_balance_inr", 0))],
        ["Scenario residual gap", _inr(recovery.get("scenario_gap_inr", 0)) + " (hypothetical only)"],
        ["Next suggested workflow", escape(str(recommendation.get("title", "Review plan")))],
    ]
    summary_table = Table(summary_rows, colWidths=[75 * mm, 93 * mm], repeatRows=1)
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#15345B")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8E1EA")),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([Paragraph("Cashflow summary", styles["GallaSection"]), summary_table])

    days = plan.get("forecast_14d", []) or []
    forecast_rows = [["Date", "P10 closing cash", "P50 closing cash", "Due outflow"]]
    for day in days[:14]:
        forecast_rows.append([
            escape(str(day.get("date", ""))),
            _inr(day.get("projected_p10_balance_inr", 0)),
            _inr(day.get("projected_p50_balance_inr", 0)),
            _inr(day.get("payable_due_inr", 0)),
        ])
    forecast_table = Table(forecast_rows, colWidths=[34 * mm, 44 * mm, 44 * mm, 46 * mm], repeatRows=1)
    forecast_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E7F1F8")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#D8E1EA")),
        ("FONTSIZE", (0, 0), (-1, -1), 7.2),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.extend([Paragraph("14-day forecast (modelled, not a bank balance)", styles["GallaSection"]), forecast_table])

    story.extend([
        Paragraph("Receivables and obligations", styles["GallaSection"]),
        Paragraph(
            f"Overdue amount ceiling: <b>{_inr(receivables.get('overdue_amount_ceiling_inr', 0))}</b>. "
            + escape(str(receivables.get("note", "No buyer ledger evidence provided.")))
            + " These amounts are excluded from baseline cash until an authoritative receipt is reconciled.",
            styles["GallaBody"],
        ),
        Spacer(1, 2 * mm),
        Paragraph(
            f"Upcoming obligation signals: <b>{int(obligations.get('count', 0) or 0)}</b>; "
            f"amount shown by the current source: <b>{_inr(obligations.get('amount_inr', 0))}</b>. "
            "Verify each invoice, due date and amount before treating it as a binding payable.",
            styles["GallaBody"],
        ),
        Paragraph("Model provenance and limitations", styles["GallaSection"]),
        Paragraph(
            escape(str(quality.get("training_data_provenance", "Model provenance not supplied.")))
            + " Model validation described here is synthetic chronological holdout only. "
            "It has not been validated on Paytm production data or approved for credit underwriting. "
            "P10 is a conservative forecast path, not a guaranteed lower bound; P50 is a median model path.",
            styles["GallaBody"],
        ),
        Spacer(1, 3 * mm),
        Paragraph("IMPORTANT: This is a student-built prototype planning brief. It is not a loan application, credit decision, lender offer, sanction letter, statutory Key Facts Statement (KFS), payment instruction or proof of funds. No lender, bank, Paytm, NPCI or settlement rail is connected. A regulated lender must independently assess the borrower, determine eligibility and pricing, issue all required disclosures and execute any approved facility through its authorised process.", styles["GallaSmall"]),
        Spacer(1, 4 * mm),
        Paragraph("Generated by Galla v8.0 | Source data must be verified by the merchant and authorised partner before use.", styles["GallaSmall"]),
    ])
    doc.build(story)
    return buffer.getvalue()
