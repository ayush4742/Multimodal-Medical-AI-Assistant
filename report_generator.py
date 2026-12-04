import os
import re
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _sanitize_text(text: str) -> str:
    """
    Replaces special Unicode punctuation (non-breaking hyphens, em-dashes,
    curly quotes, bullets) that render as black boxes (■) in ReportLab's
    standard Helvetica/Arial fonts, and escapes XML special chars.
    """
    if not text:
        return ""

    replacements = {
        "\u2010": "-",   # hyphen
        "\u2011": "-",   # non-breaking hyphen (causes ■ in COVID-19 / over-the-counter)
        "\u2012": "-",   # figure dash
        "\u2013": "-",   # en dash
        "\u2014": " - ", # em dash
        "\u2212": "-",   # minus sign
        "\u2018": "'",   # left single quote
        "\u2019": "'",   # right single quote
        "\u201c": '"',   # left double quote
        "\u201d": '"',   # right double quote
        "\u2022": "*",   # bullet
        "\u00a0": " ",   # non-breaking space
    }
    for bad_char, clean_char in replacements.items():
        text = text.replace(bad_char, clean_char)

    # Escape XML entities so ReportLab Paragraph doesn't break on <, >, &
    text = (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    return text.strip()


def _parse_doctor_response(raw_response: str):
    """
    Extracts Assessment, Severity, and Recommendation if appended in the text,
    so they render in dedicated structured cards instead of one raw block.
    """
    clean = _sanitize_text(raw_response)

    severity = "MODERATE"
    recommendation = "Monitor symptoms closely and consult a licensed physician if symptoms persist or worsen."
    assessment = clean

    # Match patterns like "Severity : LOW" or "Severity: HIGH"
    sev_match = re.search(
        r"Severity\s*:\s*[-*]?\s*(LOW|MODERATE|HIGH|CRITICAL|MILD|SEVERE)",
        clean,
        re.IGNORECASE,
    )
    if sev_match:
        severity = sev_match.group(1).upper()

    # Match "Recommendation : ..."
    rec_match = re.search(
        r"Recommendation\s*:\s*(.+)$",
        clean,
        re.IGNORECASE | re.DOTALL,
    )
    if rec_match:
        recommendation = rec_match.group(1).strip()

    # Strip trailing Severity / Recommendation metadata from main assessment body
    assessment = re.split(
        r"\s*Severity\s*:",
        clean,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0].strip()

    # Remove UI-only prompt filler if present
    assessment = re.sub(
        r"The medical report is now available\.\s*Please download it for your records\.?",
        "",
        assessment,
        flags=re.IGNORECASE,
    ).strip()

    return assessment, severity, recommendation


def _severity_colors(severity: str):
    sev = severity.upper()
    if sev in ("HIGH", "SEVERE", "CRITICAL"):
        return colors.HexColor("#FEE2E2"), colors.HexColor("#B91C1C")
    if sev in ("MODERATE",):
        return colors.HexColor("#FEF3C7"), colors.HexColor("#B45309")
    return colors.HexColor("#DCFCE7"), colors.HexColor("#15803D")


def generate_medical_report(patient_text, doctor_response, output_path="medical_report.pdf"):
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=0.65 * inch,
        leftMargin=0.65 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
    )

    styles = getSampleStyleSheet()

    # Palette
    primary_dark = colors.HexColor("#0F172A")
    primary_teal = colors.HexColor("#0D9488")
    soft_bg = colors.HexColor("#F8FAFC")
    border_gray = colors.HexColor("#CBD5E1")
    text_dark = colors.HexColor("#1E293B")
    text_muted = colors.HexColor("#64748B")

    # Custom Styles
    header_title_style = ParagraphStyle(
        "HeaderTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=colors.white,
        alignment=TA_LEFT,
    )
    header_sub_style = ParagraphStyle(
        "HeaderSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#CCFBF1"),
        alignment=TA_LEFT,
    )
    header_meta_style = ParagraphStyle(
        "HeaderMeta",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=colors.white,
        alignment=TA_RIGHT,
    )
    section_heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        leading=15,
        textColor=primary_teal,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "CleanBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=15.5,
        textColor=text_dark,
        alignment=TA_LEFT,
    )
    disclaimer_style = ParagraphStyle(
        "DisclaimerStyle",
        parent=styles["BodyText"],
        fontName="Helvetica-Oblique",
        fontSize=8.8,
        leading=12.5,
        textColor=text_muted,
    )

    now = datetime.now()
    formatted_date = now.strftime("%d %b %Y, %I:%M %p")
    report_id = f"AID-{now.strftime('%Y%m%d-%H%M')}"

    clean_symptoms = _sanitize_text(patient_text) or "Not specified"
    assessment_text, severity_label, recommendation_text = _parse_doctor_response(doctor_response)
    badge_bg, badge_fg = _severity_colors(severity_label)

    story = []

    # ---------------------------------------------------------
    # 1. Top Clinical Header Banner
    # ---------------------------------------------------------
    header_table = Table(
        [
            [
                Paragraph(
                    "<b>AI DOCTOR CONSULTATION REPORT</b><br/>"
                    "<font size='9' color='#CCFBF1'>Automated Clinical Triage &amp; Preliminary Assessment Summary</font>",
                    header_title_style,
                ),
                Paragraph(
                    f"<b>Report ID:</b> {report_id}<br/>"
                    f"<b>Date:</b> {formatted_date}<br/>"
                    "<b>Status:</b> Completed",
                    header_meta_style,
                ),
            ]
        ],
        colWidths=[4.5 * inch, 2.4 * inch],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), primary_dark),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 14),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
                ("LEFTPADDING", (0, 0), (-1, -1), 16),
                ("RIGHTPADDING", (0, 0), (-1, -1), 16),
            ]
        )
    )
    story.append(header_table)
    story.append(Spacer(1, 14))

    # ---------------------------------------------------------
    # 2. Triage & Consultation Metadata Strip
    # ---------------------------------------------------------
    sev_style = ParagraphStyle(
        "SevBadge",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        textColor=badge_fg,
        alignment=TA_CENTER,
    )
    meta_label_style = ParagraphStyle(
        "MetaLabel",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        textColor=text_muted,
    )
    meta_val_style = ParagraphStyle(
        "MetaVal",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        textColor=text_dark,
    )

    meta_table = Table(
        [
            [
                Paragraph("CONSULTATION TYPE", meta_label_style),
                Paragraph("TRIAGE SEVERITY", meta_label_style),
                Paragraph("FOLLOW-UP ACTION", meta_label_style),
            ],
            [
                Paragraph("AI Multimodal Triage", meta_val_style),
                Paragraph(severity_label, sev_style),
                Paragraph("Physician Review Advised", meta_val_style),
            ],
        ],
        colWidths=[2.3 * inch, 2.0 * inch, 2.6 * inch],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), soft_bg),
                ("BACKGROUND", (1, 1), (1, 1), badge_bg),
                ("BOX", (0, 0), (-1, -1), 0.75, border_gray),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, border_gray),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 10))

    # ---------------------------------------------------------
    # 3. Reported Patient Symptoms Card
    # ---------------------------------------------------------
    story.append(Paragraph("1. REPORTED SYMPTOMS &amp; PATIENT NOTES", section_heading_style))
    symptoms_box = Table(
        [[Paragraph(clean_symptoms, body_style)]],
        colWidths=[6.9 * inch],
    )
    symptoms_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), soft_bg),
                ("LINEBEFORE", (0, 0), (0, -1), 3.5, primary_teal),
                ("BOX", (0, 0), (-1, -1), 0.5, border_gray),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    story.append(symptoms_box)

    # ---------------------------------------------------------
    # 4. Clinical Assessment
    # ---------------------------------------------------------
    story.append(Paragraph("2. PRELIMINARY CLINICAL ASSESSMENT", section_heading_style))
    assessment_box = Table(
        [[Paragraph(assessment_text, body_style)]],
        colWidths=[6.9 * inch],
    )
    assessment_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.75, border_gray),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    story.append(assessment_box)

    # ---------------------------------------------------------
    # 5. Recommended Next Steps
    # ---------------------------------------------------------
    story.append(Paragraph("3. RECOMMENDED NEXT STEPS &amp; CARE PLAN", section_heading_style))
    rec_box = Table(
        [[Paragraph(f"<b>Action Plan:</b> {recommendation_text}", body_style)]],
        colWidths=[6.9 * inch],
    )
    rec_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F0FDFA")),
                ("LINEBEFORE", (0, 0), (0, -1), 3.5, primary_teal),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#99F6E4")),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    story.append(rec_box)

    # ---------------------------------------------------------
    # 6. Footer & Medical Disclaimer
    # ---------------------------------------------------------
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=0.75, color=border_gray))
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "<b>Medical Disclaimer:</b> This report is generated by an AI clinical assistant for informational "
            "and educational purposes only. It does not constitute a formal medical diagnosis, prescription, or "
            "substitute for professional medical advice. Seek immediate emergency care if you experience severe "
            "chest pain, difficulty breathing, confusion, or rapidly worsening symptoms.",
            disclaimer_style,
        )
    )

    doc.build(story)
    return os.path.abspath(output_path)