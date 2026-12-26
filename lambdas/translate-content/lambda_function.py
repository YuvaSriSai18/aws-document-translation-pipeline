
import boto3
import os
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client("s3")
translate = boto3.client("translate")

SOURCE_LANGUAGE = "en"
TARGET_LANGUAGE = "te"

# Stay below Amazon Translate's 10,000-byte request limit.
MAX_CHUNK_BYTES = 9000


def split_text(text, max_bytes=MAX_CHUNK_BYTES):
    """
    Split text into chunks without exceeding the UTF-8 byte limit.
    Prefer splitting at word boundaries.
    """

    chunks = []
    current = ""

    words = text.split(" ")

    for word in words:
        candidate = word if not current else current + " " + word

        if len(candidate.encode("utf-8")) <= max_bytes:
            current = candidate
            continue

        if current:
            chunks.append(current)
            current = ""

        # Handle an unusually long individual word.
        if len(word.encode("utf-8")) > max_bytes:
            part = ""

            for character in word:
                if len((part + character).encode("utf-8")) > max_bytes:
                    chunks.append(part)
                    part = character
                else:
                    part += character

            current = part
        else:
            current = word

    if current:
        chunks.append(current)

    return chunks


def translate_text(text):
    """Translate text from English to Telugu."""

    chunks = split_text(text)

    translated_chunks = []

    logger.info(f"Total translation chunks: {len(chunks)}")

    for index, chunk in enumerate(chunks, start=1):

        logger.info(
            f"Translating chunk {index}/{len(chunks)}"
        )

        response = translate.translate_text(
            Text=chunk,
            SourceLanguageCode=SOURCE_LANGUAGE,
            TargetLanguageCode=TARGET_LANGUAGE
        )

        translated_chunks.append(
            response["TranslatedText"]
        )

    return " ".join(translated_chunks), len(chunks)


def lambda_handler(event, context):

    try:
        logger.info("Starting TranslateContent Lambda")
        logger.info(f"Received event: {event}")

        # Step 1: Read metadata from previous Lambda
        bucket = event["bucket"]
        extracted_key = event["extractedKey"]
        filename = event["fileName"]

        # Step 2: Download extracted text from S3
        logger.info(
            f"Downloading extracted content: {extracted_key}"
        )

        response = s3.get_object(
            Bucket=bucket,
            Key=extracted_key
        )

        extracted_text = response["Body"].read().decode("utf-8")

        if not extracted_text.strip():
            raise ValueError("Extracted document is empty")

        logger.info(
            f"Extracted text size: {len(extracted_text.encode('utf-8'))} bytes"
        )

        # Step 3: Translate English to Telugu
        translated_text, chunk_count = translate_text(
            extracted_text
        )

        if not translated_text.strip():
            raise ValueError("Translation returned empty content")

        # Step 4: Generate destination S3 key
        translated_key = (
            f"staging/translated/{filename}.txt"
        )

        # Step 5: Upload translated text to S3
        s3.put_object(
            Bucket=bucket,
            Key=translated_key,
            Body=translated_text.encode("utf-8"),
            ContentType="text/plain; charset=utf-8"
        )

        logger.info(
            f"Translated content saved: {translated_key}"
        )

        # Step 6: Return metadata to Step Functions
        return {
            "status": "SUCCESS",
            "bucket": bucket,
            "inputKey": event.get("inputKey"),
            "extractedKey": extracted_key,
            "translatedKey": translated_key,
            "fileName": filename,
            "sourceLanguage": SOURCE_LANGUAGE,
            "targetLanguage": TARGET_LANGUAGE,
            "chunkCount": chunk_count,
            "translatedCharacterCount": len(translated_text),
            "message": "Document translated successfully"
        }

    except Exception:
        logger.exception("Translation failed")
        raise
