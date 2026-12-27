#!/usr/bin/env python3
"""Local document pipeline test: validate/extract/generate locally; translate with Amazon Translate.

Install:
    pip install boto3 pypdf python-docx reportlab

Run:
    python local_pipeline_test.py path/to/input.pdf
    python local_pipeline_test.py path/to/input.docx --region us-east-1
    python local_pipeline_test.py path/to/input.txt --output-dir results
    python local_pipeline_test.py path/to/input.pdf --font path/to/NotoSansTelugu-Regular.ttf

AWS credentials are read through boto3's normal credential chain. The AWS identity
needs translate:TranslateText permission. No S3 operations are performed.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}
DEFAULT_MAX_FILE_MB = 10
TRANSLATE_CHUNK_LIMIT_BYTES = 9000


class PipelineTestError(Exception):
    pass


def validate_document(file_path: Path, max_file_mb: int = DEFAULT_MAX_FILE_MB) -> Path:
    """Validate file existence, extension, size and basic file signature locally."""
    path = file_path.expanduser().resolve()

    if not path.exists() or not path.is_file():
        raise PipelineTestError(f"Input file does not exist or is not a file: {path}")
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise PipelineTestError(
            f"Unsupported extension '{path.suffix}'. Supported: PDF, DOCX, TXT."
        )
    if path.stat().st_size == 0:
        raise PipelineTestError("Input file is empty.")
    if path.stat().st_size > max_file_mb * 1024 * 1024:
        raise PipelineTestError(f"Input exceeds the configured {max_file_mb} MB limit.")

    with path.open("rb") as stream:
        header = stream.read(8)

    if path.suffix.lower() == ".pdf" and not header.startswith(b"%PDF-"):
        raise PipelineTestError("File has a .pdf extension but does not have a PDF signature.")
    if path.suffix.lower() == ".docx" and not header.startswith(b"PK"):
        raise PipelineTestError("File has a .docx extension but does not look like a DOCX ZIP file.")

    print(f"[PASS] Validate document: {path.name}")
    return path


def extract_content(file_path: Path) -> str:
    """Extract text locally from PDF, DOCX or TXT. Does not call AWS."""
    suffix = file_path.suffix.lower()

    try:
        if suffix == ".txt":
            extracted = file_path.read_text(encoding="utf-8-sig")

        elif suffix == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(str(file_path))
            extracted = "\n\n".join(page.extract_text() or "" for page in reader.pages)

        elif suffix == ".docx":
            from docx import Document

            doc = Document(str(file_path))
            parts = [p.text for p in doc.paragraphs if p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    if any(cells):
                        parts.append(" | ".join(cells))
            extracted = "\n".join(parts)

        else:
            raise PipelineTestError(f"Unsupported file extension: {suffix}")

    except PipelineTestError:
        raise
    except Exception as exc:
        raise PipelineTestError(f"Text extraction failed: {exc}") from exc

    extracted = extracted.strip()
    if not extracted:
        raise PipelineTestError(
            "No text was extracted. The PDF may be scanned/image-only; this script does not perform OCR."
        )

    print(f"[PASS] Extract content: {len(extracted)} characters")
    return extracted


def split_utf8_chunks(text: str, max_bytes: int = TRANSLATE_CHUNK_LIMIT_BYTES) -> list[str]:
    """Split on Unicode character boundaries so every chunk stays within the byte limit."""
    chunks: list[str] = []
    current: list[str] = []
    current_size = 0

    for char in text:
        char_size = len(char.encode("utf-8"))
        if current and current_size + char_size > max_bytes:
            chunks.append("".join(current))
            current = []
            current_size = 0
        current.append(char)
        current_size += char_size

    if current:
        chunks.append("".join(current))
    return chunks


def translate_with_aws(
    text: str, region: str, source_language: str = "en", target_language: str = "te"
) -> str:
    """Call Amazon Translate TranslateText. This is the only AWS-dependent stage."""
    if not text.strip():
        raise PipelineTestError("Cannot translate empty text.")

    try:
        import boto3

        client = boto3.client("translate", region_name=region)
        chunks = split_utf8_chunks(text)
        translated_chunks = []

        print(
            f"[INFO] Amazon Translate: {source_language} -> {target_language}; "
            f"{len(chunks)} chunk(s), region={region}"
        )

        for number, chunk in enumerate(chunks, start=1):
            response = client.translate_text(
                Text=chunk,
                SourceLanguageCode=source_language,
                TargetLanguageCode=target_language,
            )
            translated = response.get("TranslatedText", "")
            if not translated:
                raise PipelineTestError(f"Amazon Translate returned empty output for chunk {number}.")
            translated_chunks.append(translated)
            print(f"       Chunk {number}/{len(chunks)} translated")

        result = "\n".join(translated_chunks).strip()
        if not result:
            raise PipelineTestError("Amazon Translate returned empty output.")
        print("[PASS] Translate content using Amazon Translate")
        return result

    except PipelineTestError:
        raise
    except ImportError as exc:
        raise PipelineTestError("boto3 is missing. Install it with: pip install boto3") from exc
    except Exception as exc:
        raise PipelineTestError(
            "Amazon Translate failed. Check AWS credentials, region, network access, "
            f"and translate:TranslateText permission. AWS error: {exc}"
        ) from exc


def generate_document(
    translated_text: str, output_path: Path, font_path: Path | None = None
) -> Path:
    """Generate translated TXT, DOCX or PDF locally. Does not call AWS."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = output_path.suffix.lower()

    try:
        if suffix == ".txt":
            output_path.write_text(translated_text, encoding="utf-8")

        elif suffix == ".docx":
            from docx import Document
            from docx.shared import Pt

            doc = Document()
            for line in translated_text.splitlines():
                paragraph = doc.add_paragraph(line)
                for run in paragraph.runs:
                    run.font.name = "Noto Sans Telugu"
                    run.font.size = Pt(11)
            doc.save(str(output_path))

        elif suffix == ".pdf":
            from xml.sax.saxutils import escape
            from reportlab.lib.enums import TA_LEFT
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import mm
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

            font_name = "Helvetica"
            if font_path:
                resolved_font = font_path.expanduser().resolve()
                if not resolved_font.is_file():
                    raise PipelineTestError(f"Font file not found: {resolved_font}")
                pdfmetrics.registerFont(TTFont("TeluguFont", str(resolved_font)))
                font_name = "TeluguFont"
            else:
                print(
                    "[WARNING] No Telugu font supplied. PDF may not render Telugu correctly. "
                    "Pass --font with a Telugu-capable TTF font."
                )

            pdf = SimpleDocTemplate(
                str(output_path), pagesize=A4,
                rightMargin=20 * mm, leftMargin=20 * mm,
                topMargin=20 * mm, bottomMargin=20 * mm,
            )
            style = ParagraphStyle(
                "TranslatedText",
                parent=getSampleStyleSheet()["BodyText"],
                fontName=font_name, fontSize=10, leading=16,
                alignment=TA_LEFT, wordWrap="CJK",
            )
            story = []
            for line in translated_text.splitlines():
                if line.strip():
                    story.extend([Paragraph(escape(line), style), Spacer(1, 4)])
                else:
                    story.append(Spacer(1, 6))
            pdf.build(story)

        else:
            raise PipelineTestError(f"Unsupported output extension: {suffix}")

    except PipelineTestError:
        raise
    except Exception as exc:
        raise PipelineTestError(f"Document generation failed: {exc}") from exc

    if not output_path.exists() or output_path.stat().st_size == 0:
        raise PipelineTestError("Generated output file is missing or empty.")

    print(f"[PASS] Generate document locally: {output_path}")
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate, extract, translate English to Telugu, and generate a local document."
    )
    parser.add_argument("input_file", type=Path, help="Input PDF, DOCX or TXT")
    parser.add_argument("--region", default="us-east-1", help="AWS region for Amazon Translate")
    parser.add_argument("--output-dir", type=Path, default=Path("local-test-output"))
    parser.add_argument("--max-file-mb", type=int, default=DEFAULT_MAX_FILE_MB)
    parser.add_argument("--font", type=Path, help="Optional Telugu-capable TTF font for PDF output")
    args = parser.parse_args()

    try:
        print("\n=== DOCUMENT PIPELINE TEST ===")
        print("Local: validation, extraction, document generation")
        print("AWS:   Amazon Translate only\n")

        source = validate_document(args.input_file, args.max_file_mb)
        extracted = extract_content(source)

        args.output_dir.mkdir(parents=True, exist_ok=True)
        extracted_path = args.output_dir / f"{source.stem}.extracted.txt"
        extracted_path.write_text(extracted, encoding="utf-8")
        print(f"[INFO] Extracted text saved: {extracted_path}")

        translated = translate_with_aws(extracted, args.region)
        translated_path = args.output_dir / f"{source.stem}.translated.txt"
        translated_path.write_text(translated, encoding="utf-8")
        print(f"[INFO] Translated text saved: {translated_path}")

        final_path = args.output_dir / f"{source.stem}.translated{source.suffix.lower()}"
        generate_document(translated, final_path, args.font)

        print("\n=== ALL PIPELINE STAGES PASSED ===")
        print(f"Final document: {final_path.resolve()}")
        return 0

    except PipelineTestError as exc:
        print(f"\n[FAIL] {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n[STOPPED] Interrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
