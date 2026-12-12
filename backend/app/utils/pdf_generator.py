from __future__ import annotations

from io import BytesIO
from typing import Iterable, Mapping, Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.money import format_money_pdf


BRAND_PRIMARY = colors.HexColor("#0F172A")   # Deep slate
BRAND_ACCENT = colors.HexColor("#2563EB")    # Fintech blue
BRAND_MUTED = colors.HexColor("#64748B")     # Slate gray
BRAND_BG = colors.HexColor("#F8FAFC")        # Light surface
BRAND_BORDER = colors.HexColor("#E2E8F0")    # Crisp hairline border


def generate_purchase_order_pdf(
    *,
    po_number: str,
    po_date: str,
    request_number: str,
    request_title: str,
    department_name: str,
    department_code: str,
    vendor_name: str,
    vendor_email: str | None,
    vendor_address: str | None,
    payment_terms: str | None,
    warranty_terms: str | None,
    delivery_days: int | None,
    currency: str,
    line_items: Iterable[Mapping[str, Any]],
    subtotal_minor: int,
    tax_minor: int,
    total_minor: int,
    approved_by_name: str,
    approved_at: str,
    status: str = "ISSUED",
) -> bytes:
    """Render a clean, professional Purchase Order PDF using ReportLab."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"SpendPilot Purchase Order {po_number}",
        author="SpendPilot",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SPTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=20,
        textColor=BRAND_PRIMARY,
        spaceAfter=2,
    )
    tagline_style = ParagraphStyle(
        "SPTagline",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        textColor=BRAND_ACCENT,
        spaceAfter=0,
    )
    po_label_style = ParagraphStyle(
        "SPPOLabel",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=14,
        textColor=BRAND_PRIMARY,
        alignment=2,
    )
    meta_right_style = ParagraphStyle(
        "SPMetaRight",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=BRAND_MUTED,
        alignment=2,
        leading=13,
    )
    section_label = ParagraphStyle(
        "SPSectionLabel",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        textColor=BRAND_MUTED,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "SPBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        textColor=BRAND_PRIMARY,
        leading=13,
    )
    bold_body = ParagraphStyle(
        "SPBoldBody",
        parent=body_style,
        fontName="Helvetica-Bold",
    )
    small_muted = ParagraphStyle(
        "SPSmallMuted",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.8,
        textColor=BRAND_MUTED,
        leading=11,
    )

    usable_width = A4[0] - 32 * mm
    story = []

    # --- Header Banner ---
    header_data = [
        [
            [
                Paragraph("SpendPilot", title_style),
                Paragraph("Intelligent Procurement. Controlled Spending.", tagline_style),
            ],
            [
                Paragraph("PURCHASE ORDER", po_label_style),
                Paragraph(
                    f"<b>PO #:</b> {po_number}<br/>"
                    f"<b>Date:</b> {po_date}<br/>"
                    f"<b>Status:</b> {status}",
                    meta_right_style,
                ),
            ],
        ]
    ]
    header_table = Table(header_data, colWidths=[usable_width * 0.55, usable_width * 0.45])
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(header_table)
    story.append(HRFlowable(width="100%", thickness=1.5, color=BRAND_ACCENT, spaceAfter=12))

    # --- Vendor & Department Details ---
    vendor_lines = [f"<b>{vendor_name}</b>"]
    if vendor_email:
        vendor_lines.append(vendor_email)
    if vendor_address:
        vendor_lines.append(vendor_address)
    vendor_block = "<br/>".join(vendor_lines)

    dept_block = (
        f"<b>{department_name}</b> ({department_code})<br/>"
        f"<b>PR Reference:</b> {request_number}<br/>"
        f"<b>Subject:</b> {request_title}"
    )

    info_data = [
        [
            Paragraph("VENDOR", section_label),
            Paragraph("BILL TO / DEPARTMENT", section_label),
        ],
        [
            Paragraph(vendor_block, body_style),
            Paragraph(dept_block, body_style),
        ],
    ]
    info_table = Table(info_data, colWidths=[usable_width * 0.5, usable_width * 0.5])
    info_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), BRAND_BG),
                ("BOX", (0, 0), (-1, -1), 0.6, BRAND_BORDER),
                ("LINEBEFORE", (1, 0), (1, -1), 0.6, BRAND_BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, 0), 8),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
                ("TOPPADDING", (0, 1), (-1, 1), 2),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 10),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(info_table)
    story.append(Spacer(1, 10))

    # --- Commercial Terms Strip ---
    terms_data = [
        [
            Paragraph(f"<b>Currency:</b> {currency}", body_style),
            Paragraph(f"<b>Payment Terms:</b> {payment_terms or 'Standard'}", body_style),
            Paragraph(
                f"<b>Delivery:</b> {f'{delivery_days} days' if delivery_days is not None else 'As agreed'}",
                body_style,
            ),
        ]
    ]
    terms_table = Table(terms_data, colWidths=[usable_width * 0.28, usable_width * 0.40, usable_width * 0.32])
    terms_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.5, BRAND_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(terms_table)
    if warranty_terms:
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"<b>Warranty Terms:</b> {warranty_terms}", small_muted))
    story.append(Spacer(1, 12))

    # --- Line Items Table ---
    col_widths = [usable_width * 0.46, usable_width * 0.12, usable_width * 0.21, usable_width * 0.21]
    rows = [
        [
            Paragraph("<b>Description</b>", ParagraphStyle("THL", parent=body_style, textColor=colors.white)),
            Paragraph("<b>Qty</b>", ParagraphStyle("THR", parent=body_style, textColor=colors.white, alignment=2)),
            Paragraph("<b>Unit Price</b>", ParagraphStyle("THR2", parent=body_style, textColor=colors.white, alignment=2)),
            Paragraph("<b>Amount</b>", ParagraphStyle("THR3", parent=body_style, textColor=colors.white, alignment=2)),
        ]
    ]

    items_list = list(line_items)
    if items_list:
        for item in items_list:
            rows.append(
                [
                    Paragraph(str(item["description"]), body_style),
                    Paragraph(str(item["quantity"]), ParagraphStyle("Q", parent=body_style, alignment=2)),
                    Paragraph(
                        format_money_pdf(int(item["unit_price_minor"]), currency),
                        ParagraphStyle("UP", parent=body_style, alignment=2),
                    ),
                    Paragraph(
                        format_money_pdf(int(item["line_total_minor"]), currency),
                        ParagraphStyle("LT", parent=body_style, alignment=2),
                    ),
                ]
            )
    else:
        rows.append(
            [
                Paragraph(request_title, body_style),
                Paragraph("1", ParagraphStyle("Q0", parent=body_style, alignment=2)),
                Paragraph(
                    format_money_pdf(subtotal_minor, currency),
                    ParagraphStyle("UP0", parent=body_style, alignment=2),
                ),
                Paragraph(
                    format_money_pdf(subtotal_minor, currency),
                    ParagraphStyle("LT0", parent=body_style, alignment=2),
                ),
            ]
        )

    items_table = Table(rows, colWidths=col_widths, repeatRows=1)
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), BRAND_PRIMARY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BRAND_BG]),
                ("GRID", (0, 0), (-1, -1), 0.4, BRAND_BORDER),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(items_table)
    story.append(Spacer(1, 10))

    # --- Totals Block ---
    totals_data = [
        [
            "",
            Paragraph("Subtotal", body_style),
            Paragraph(
                format_money_pdf(subtotal_minor, currency),
                ParagraphStyle("TR1", parent=body_style, alignment=2),
            ),
        ],
        [
            "",
            Paragraph("Tax / GST", body_style),
            Paragraph(
                format_money_pdf(tax_minor, currency),
                ParagraphStyle("TR2", parent=body_style, alignment=2),
            ),
        ],
        [
            "",
            Paragraph("<b>Total Amount</b>", bold_body),
            Paragraph(
                f"<b>{format_money_pdf(total_minor, currency)}</b>",
                ParagraphStyle("TR3", parent=bold_body, alignment=2, textColor=BRAND_ACCENT),
            ),
        ],
    ]
    totals_table = Table(
        totals_data,
        colWidths=[usable_width * 0.56, usable_width * 0.22, usable_width * 0.22],
    )
    totals_table.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (1, 2), (2, 2), 1.0, BRAND_PRIMARY),
                ("BACKGROUND", (1, 2), (2, 2), BRAND_BG),
                ("TOPPADDING", (1, 0), (2, -1), 5),
                ("BOTTOMPADDING", (1, 0), (2, -1), 5),
                ("LEFTPADDING", (1, 0), (2, -1), 8),
                ("RIGHTPADDING", (1, 0), (2, -1), 8),
            ]
        )
    )
    story.append(totals_table)
    story.append(Spacer(1, 18))

    # --- Approval Verification Box ---
    approval_data = [
        [
            Paragraph("APPROVAL AUTHORIZATION", section_label),
            Paragraph("DOCUMENT INTEGRITY", section_label),
        ],
        [
            Paragraph(
                f"<b>Approved By:</b> {approved_by_name}<br/>"
                f"<b>Approved On:</b> {approved_at}",
                body_style,
            ),
            Paragraph(
                "Approved through SpendPilot human-in-the-loop workflow with deterministic budget verification.",
                small_muted,
            ),
        ],
    ]
    approval_table = Table(approval_data, colWidths=[usable_width * 0.52, usable_width * 0.48])
    approval_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.6, BRAND_BORDER),
                ("BACKGROUND", (0, 0), (-1, -1), BRAND_BG),
                ("TOPPADDING", (0, 0), (-1, 0), 7),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
                ("TOPPADDING", (0, 1), (-1, 1), 2),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(approval_table)
    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "This is a computer-generated Purchase Order issued via SpendPilot. "
            "All amounts are calculated using exact integer minor-unit precision.",
            ParagraphStyle("Footer", parent=small_muted, alignment=1),
        )
    )

    doc.build(story)
    return buffer.getvalue()
