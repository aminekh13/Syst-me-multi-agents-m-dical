"""
pdf_export.py – Bonus: PDF export of the final clinical report.
Uses reportlab to generate a professional PDF.
"""
import io
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, HRFlowable, Table, TableStyle
)


TEAL = colors.HexColor("#0F6E56")
LIGHT_TEAL = colors.HexColor("#E1F5EE")
GRAY = colors.HexColor("#5F5E5A")
LIGHT_GRAY = colors.HexColor("#F1EFE8")
RED = colors.HexColor("#A32D2D")


def generate_pdf(state: dict) -> bytes:
    """
    Generates a PDF clinical orientation report from the consultation state.
    Returns raw PDF bytes.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2.5 * cm,
        bottomMargin=2.5 * cm,
    )

    styles = getSampleStyleSheet()
    story = []

    # ── Custom styles ──────────────────────────────────────────────────────
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=20,
        textColor=TEAL,
        spaceAfter=4,
        fontName="Helvetica-Bold",
    )
    subtitle_style = ParagraphStyle(
        "Subtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=GRAY,
        spaceAfter=16,
    )
    section_style = ParagraphStyle(
        "Section",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=TEAL,
        spaceBefore=14,
        spaceAfter=6,
        fontName="Helvetica-Bold",
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=10,
        leading=15,
        textColor=colors.black,
    )
    disclaimer_style = ParagraphStyle(
        "Disclaimer",
        parent=styles["Normal"],
        fontSize=8,
        leading=12,
        textColor=RED,
        backColor=colors.HexColor("#FCEBEB"),
        borderPadding=(8, 8, 8, 8),
    )
    label_style = ParagraphStyle(
        "Label",
        parent=styles["Normal"],
        fontSize=9,
        textColor=GRAY,
    )

    # ── Header ─────────────────────────────────────────────────────────────
    story.append(Paragraph("Rapport d'Orientation Clinique Préliminaire", title_style))
    story.append(Paragraph(
        "Système multi-agents académique — LangGraph + FastAPI + MCP",
        subtitle_style,
    ))
    story.append(HRFlowable(width="100%", thickness=1, color=TEAL))
    story.append(Spacer(1, 12))

    # ── Patient info table ─────────────────────────────────────────────────
    thread_id = state.get("thread_id", "N/A")
    patient_name = state.get("patient_name", "—")
    patient_age = state.get("patient_age", "—")
    now = datetime.now().strftime("%d/%m/%Y à %H:%M")

    info_data = [
        ["Référence", thread_id[:8].upper() if thread_id != "N/A" else "N/A"],
        ["Patient", patient_name],
        ["Âge", f"{patient_age} ans" if patient_age and patient_age != "—" else "—"],
        ["Date de consultation", now],
        ["Statut", "Consultation complétée"],
    ]
    info_table = Table(info_data, colWidths=[5 * cm, 12 * cm])
    info_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT_TEAL),
        ("TEXTCOLOR", (0, 0), (0, -1), TEAL),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (1, 0), (-1, -1), [colors.white, LIGHT_GRAY]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#D3D1C7")),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 16))

    # ── Motif de consultation ──────────────────────────────────────────────
    story.append(Paragraph("1. Motif de consultation", section_style))
    initial = state.get("patient_initial_case", "Non renseigné")
    story.append(Paragraph(initial, body_style))
    story.append(Spacer(1, 8))

    # ── Anamnèse ───────────────────────────────────────────────────────────
    story.append(Paragraph("2. Anamnèse — Questions cliniques", section_style))
    answers = state.get("patient_answers", [])
    if answers:
        for i, qa in enumerate(answers, 1):
            story.append(Paragraph(
                f"<b>Q{i}.</b> {qa.get('question', '')}",
                ParagraphStyle("Q", parent=body_style, textColor=TEAL, spaceBefore=6),
            ))
            story.append(Paragraph(
                f"→ {qa.get('answer', '')}",
                ParagraphStyle("A", parent=body_style, leftIndent=12),
            ))
    else:
        story.append(Paragraph("Aucune réponse enregistrée.", body_style))
    story.append(Spacer(1, 8))

    # ── Synthèse clinique ─────────────────────────────────────────────────
    story.append(Paragraph("3. Synthèse clinique préliminaire", section_style))
    summary = state.get("diagnostic_summary", "Non disponible")
    # Strip markdown for PDF
    clean_summary = summary.replace("**", "").replace("##", "").replace("#", "")
    story.append(Paragraph(clean_summary.replace("\n", "<br/>"), body_style))
    story.append(Spacer(1, 8))

    # ── Recommandations intermédiaires ─────────────────────────────────────
    story.append(Paragraph("4. Recommandations intermédiaires", section_style))
    interim = state.get("interim_care", "Non disponible")
    clean_interim = interim.replace("**", "").replace("⚠️", "[URGENT]").replace("📋", "")
    story.append(Paragraph(clean_interim.replace("\n", "<br/>"), body_style))
    story.append(Spacer(1, 8))

    # ── Avis médecin ──────────────────────────────────────────────────────
    story.append(Paragraph("5. Évaluation et traitement — Médecin traitant", section_style))
    treatment = state.get("physician_treatment", "Non renseigné")
    notes = state.get("physician_notes", "")
    story.append(Paragraph(f"<b>Traitement / conduite à tenir :</b> {treatment}", body_style))
    if notes:
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"<b>Notes complémentaires :</b> {notes}", body_style))
    story.append(Spacer(1, 16))

    # ── Disclaimer ────────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#F09595")))
    story.append(Spacer(1, 8))
    disclaimer_text = (
        "⚕ AVERTISSEMENT : Ce rapport est issu d'un système d'orientation clinique préliminaire "
        "à des fins exclusivement académiques (Pr. Mohamed YOUSSFI). Ce système ne remplace pas "
        "une consultation médicale. Il ne constitue pas un dispositif médical et ne fournit aucun "
        "diagnostic définitif. Les informations sont préliminaires et indicatives. Consultez "
        "impérativement un professionnel de santé qualifié."
    )
    story.append(Paragraph(disclaimer_text, disclaimer_style))

    doc.build(story)
    buffer.seek(0)
    return buffer.read()
