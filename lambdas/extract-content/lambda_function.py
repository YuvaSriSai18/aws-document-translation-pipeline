
import boto3
import io
import os
import logging

from pypdf import PdfReader
from docx import Document

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client("s3")


def extract_pdf(file_bytes):
    """Extract text from a PDF document."""
    pdf = PdfReader(io.BytesIO(file_bytes))

    pages = []

    for page_number, page in enumerate(pdf.pages, start=1):
        page_text = page.extract_text() or ""

        pages.append(
            f"--- Page {page_number} ---\n{page_text}"
        )

    return "\n\n".join(pages)


def extract_docx(file_bytes):
    """Extract paragraphs and tables from a DOCX document."""
    document = Document(io.BytesIO(file_bytes))

    content = []

    # Extract paragraphs
    for paragraph in document.paragraphs:
        if paragraph.text.strip():
            content.append(paragraph.text)

    # Extract tables
    for table in document.tables:
        for row in table.rows:
            row_data = [
                cell.text.strip()
                for cell in row.cells
            ]

            content.append(" | ".join(row_data))

    return "\n".join(content)


def extract_txt(file_bytes):
    """Extract text from a TXT document."""
    return file_bytes.decode("utf-8-sig")


def lambda_handler(event, context):

    try:
        logger.info("Starting document extraction")
        logger.info(f"Received event: {event}")

        # Step 1: Read input metadata
        bucket = event["bucket"]
        input_key = event["inputKey"]
        extension = event["fileExtension"].lower()

        # Step 2: Download original document from S3
        logger.info(f"Downloading document: {input_key}")

        response = s3.get_object(
            Bucket=bucket,
            Key=input_key
        )

        file_bytes = response["Body"].read()

        logger.info(
            f"Downloaded {len(file_bytes)} bytes"
        )

        # Step 3: Extract content based on file type
        if extension == ".pdf":
            extracted_text = extract_pdf(file_bytes)

        elif extension == ".docx":
            extracted_text = extract_docx(file_bytes)

        elif extension == ".txt":
            extracted_text = extract_txt(file_bytes)

        else:
            raise ValueError(
                f"Unsupported file format: {extension}"
            )

        # Step 4: Validate extracted content
        if not extracted_text.strip():
            raise ValueError(
                "No readable text found in the document"
            )

        # Step 5: Create output S3 key
        filename = os.path.basename(input_key)

        extracted_key = (
            f"staging/extracted/{filename}.txt"
        )

        # Step 6: Upload extracted text to S3
        s3.put_object(
            Bucket=bucket,
            Key=extracted_key,
            Body=extracted_text.encode("utf-8"),
            ContentType="text/plain; charset=utf-8"
        )

        logger.info(
            f"Extracted content saved to: {extracted_key}"
        )

        # Step 7: Return metadata to Step Functions
        return {
            "status": "SUCCESS",
            "bucket": bucket,
            "inputKey": input_key,
            "extractedKey": extracted_key,
            "fileName": filename,
            "fileExtension": extension,
            "fileSize": len(file_bytes),
            "characterCount": len(extracted_text),
            "message": "Document content extracted successfully"
        }

    except Exception as error:
        logger.exception("Document extraction failed")
        raise
