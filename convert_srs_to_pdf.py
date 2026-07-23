import os
import re
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

def srs_markdown_to_pdf(md_filepath, pdf_filepath):
    with open(md_filepath, "r", encoding="utf-8") as f:
        text = f.read()

    doc = SimpleDocTemplate(
        pdf_filepath,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#1A202C"),
        spaceAfter=6
    )

    subtitle_style = ParagraphStyle(
        'DocSubTitle',
        parent=styles['Normal'],
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#4A5568"),
        spaceAfter=12
    )

    h2_style = ParagraphStyle(
        'Heading2_Custom',
        parent=styles['Heading2'],
        fontSize=13,
        leading=16,
        textColor=colors.HexColor("#2B6CB0"),
        spaceBefore=12,
        spaceAfter=6
    )

    h3_style = ParagraphStyle(
        'Heading3_Custom',
        parent=styles['Heading3'],
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#2D3748"),
        spaceBefore=8,
        spaceAfter=4
    )

    body_style = ParagraphStyle(
        'Body_Custom',
        parent=styles['Normal'],
        fontSize=9,
        leading=12.5,
        textColor=colors.HexColor("#2D3748"),
        spaceAfter=5
    )

    code_style = ParagraphStyle(
        'Code_Custom',
        parent=styles['Normal'],
        fontName='Courier',
        fontSize=8,
        leading=10,
        textColor=colors.HexColor("#1A202C"),
        backColor=colors.HexColor("#EDF2F7"),
        borderColor=colors.HexColor("#CBD5E0"),
        borderWidth=0.5,
        borderPadding=5,
        spaceBefore=4,
        spaceAfter=5
    )

    story = []
    lines = text.split("\n")
    in_code_block = False
    code_lines = []

    for line in lines:
        if line.startswith("```"):
            if in_code_block:
                code_text = "<br/>".join([c.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace(" ", "&nbsp;") for c in code_lines])
                story.append(Paragraph(code_text, code_style))
                story.append(Spacer(1, 4))
                code_lines = []
                in_code_block = False
            else:
                in_code_block = True
                code_lines = []
            continue

        if in_code_block:
            code_lines.append(line)
            continue

        if not line.strip():
            continue

        if line.startswith("# "):
            title_text = line[2:].strip()
            story.append(Paragraph(f"<b>{title_text}</b>", title_style))
            story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#2B6CB0"), spaceAfter=8))
        elif line.startswith("## "):
            subtitle_text = line[3:].strip()
            if "Document Version" in subtitle_text or "Project Predator" in subtitle_text:
                story.append(Paragraph(subtitle_text, subtitle_style))
            else:
                story.append(Paragraph(f"<b>{subtitle_text}</b>", h2_style))
                story.append(HRFlowable(width="100%", thickness=0.75, color=colors.HexColor("#CBD5E0"), spaceAfter=4))
        elif line.startswith("### "):
            story.append(Paragraph(f"<b>{line[4:].strip()}</b>", h3_style))
        else:
            formatted = line.strip()
            formatted = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', formatted)
            formatted = re.sub(r'`(.*?)`', r'<font face="Courier" color="#2B6CB0">\1</font>', formatted)
            story.append(Paragraph(formatted, body_style))

    doc.build(story)
    print(f"Successfully generated SRS PDF at: {pdf_filepath}")

if __name__ == "__main__":
    md_file = r"E:\Coding\TMG\PREDATOR_PRODUCTION\PREDATOR_SRS_DOCUMENT.md"
    pdf_file = r"E:\Coding\TMG\PREDATOR_PRODUCTION\PREDATOR_SRS_DOCUMENT.pdf"
    srs_markdown_to_pdf(md_file, pdf_file)
