
import boto3
import os
import io
import logging
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from docx.shared import Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


# ==========================================
# CONFIGURATION
# ==========================================

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client("s3")

FONT_PATH = "/opt/fonts/NotoSansTelugu.ttf"

SUPPORTED_EXTENSIONS = [".pdf", ".docx", ".txt"]


# ==========================================
# DOCX FONT CONFIGURATION
# ==========================================

def set_docx_font(run):
    """Set Telugu-capable font for DOCX text."""

    run.font.name = "Noto Sans Telugu"
    run.font.size = Pt(11)

    r_pr = run._element.get_or_add_rPr()
    r_fonts = r_pr.rFonts

    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.insert(0, r_fonts)

    r_fonts.set(qn("w:ascii"), "Noto Sans Telugu")
    r_fonts.set(qn("w:hAnsi"), "Noto Sans Telugu")
    r_fonts.set(qn("w:eastAsia"), "Noto Sans Telugu")
    r_fonts.set(qn("w:cs"), "Noto Sans Telugu")


# ==========================================
# TXT GENERATION
# ==========================================

def generate_txt(text):
    """Generate plain text document."""

    return text.encode("utf-8")


# ==========================================
# DOCX GENERATION
# ==========================================

def generate_docx(text):
    """Generate a DOCX document."""

    document = Document()

    document.add_heading(
        "Translated Document - Telugu",
        level=1
    )

    for paragraph_text in text.splitlines():

        paragraph = document.add_paragraph()

        run = paragraph.add_run(paragraph_text)

        set_docx_font(run)

    output = io.BytesIO()

    document.save(output)

    return output.getvalue()


# ==========================================
# PDF GENERATION
# ==========================================

def generate_pdf(text):
    """Generate a PDF document using Telugu font."""

    if not os.path.exists(FONT_PATH):

        raise FileNotFoundError(
            f"Telugu font not found: {FONT_PATH}"
        )

    # Register Telugu font
    pdfmetrics.registerFont(
        TTFont("NotoTelugu", FONT_PATH)
    )

    output = io.BytesIO()

    pdf = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "TeluguTitle",
        parent=styles["Title"],
        fontName="NotoTelugu",
        fontSize=16,
        leading=24
    )

    body_style = ParagraphStyle(
        "TeluguBody",
        parent=styles["Normal"],
        fontName="NotoTelugu",
        fontSize=11,
        leading=18,
        alignment=TA_LEFT,
        wordWrap="CJK"
    )

    elements = [
        Paragraph(
            "తెలుగు అనువాద పత్రం",
            title_style
        ),
        Spacer(1, 12)
    ]

    for line in text.splitlines():

        if line.strip():

            safe_line = escape(line)

            elements.append(
                Paragraph(safe_line, body_style)
            )

        else:

            elements.append(
                Spacer(1, 8)
            )

    pdf.build(elements)

    return output.getvalue()


# ==========================================
# LAMBDA HANDLER
# ==========================================

def lambda_handler(event, context):

    try:

        logger.info("Starting GenerateDocument Lambda")

        logger.info(f"Received event: {event}")

        # Step 1: Read input metadata
        bucket = event["bucket"]

        translated_key = event["translatedKey"]

        filename = event["fileName"]

        # Use fileExtension if available.
        # Otherwise, derive it from the filename.
        extension = (
            event.get("fileExtension")
            or Path(filename).suffix
        ).lower()

        logger.info(
            f"Processing document: {filename}, "
            f"Extension: {extension}"
        )

        # Validate document extension
        if extension not in SUPPORTED_EXTENSIONS:

            raise ValueError(
                f"Unsupported document format: {extension}"
            )

        # Step 2: Download translated text from S3
        logger.info(
            f"Downloading translated content: {translated_key}"
        )

        response = s3.get_object(
            Bucket=bucket,
            Key=translated_key
        )

        translated_text = (
            response["Body"].read().decode("utf-8")
        )

        if not translated_text.strip():

            raise ValueError(
                "Translated document is empty"
            )

        logger.info(
            f"Downloaded translated text: "
            f"{len(translated_text)} characters"
        )

        # Step 3: Generate document based on original format
        if extension == ".txt":

            document_bytes = generate_txt(
                translated_text
            )

            content_type = (
                "text/plain; charset=utf-8"
            )

        elif extension == ".docx":

            document_bytes = generate_docx(
                translated_text
            )

            content_type = (
                "application/vnd.openxmlformats-officedocument."
                "wordprocessingml.document"
            )

        elif extension == ".pdf":

            document_bytes = generate_pdf(
                translated_text
            )

            content_type = "application/pdf"

        # Step 4: Generate destination S3 key
        generated_key = f"output/{filename}"

        # Step 5: Upload generated document to S3
        s3.put_object(
            Bucket=bucket,
            Key=generated_key,
            Body=document_bytes,
            ContentType=content_type
        )

        logger.info(
            f"Generated document saved: {generated_key}"
        )

        # Step 6: Return metadata to Step Functions
        return {
            "status": "SUCCESS",
            "bucket": bucket,
            "inputKey": event.get("inputKey"),
            "translatedKey": translated_key,
            "generatedKey": generated_key,
            "fileName": filename,
            "fileExtension": extension,
            "generatedFileSize": len(document_bytes),
            "targetLanguage": "te",
            "message": "Document generated successfully"
        }

    except Exception:

        logger.exception(
            "Document generation failed"
        )

        raise
