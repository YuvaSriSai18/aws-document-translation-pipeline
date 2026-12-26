
import os
import boto3
from urllib.parse import unquote_plus
from botocore.exceptions import ClientError

# Configuration
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_FILE_SIZE_MB = 10

# Initialize S3 client
s3 = boto3.client("s3")


def lambda_handler(event, context):

    try:
        # 1. Extract EventBridge details
        detail = event.get("detail", {})

        bucket = detail.get("bucket", {}).get("name")
        obj = detail.get("object", {})

        key = unquote_plus(obj.get("key", ""))

        # 2. Validate required fields
        if not bucket or not key:
            raise ValueError("Missing bucket name or object key")

        # 3. Validate input folder
        if not key.startswith("input/"):
            raise ValueError("Document must be inside input/ folder")

        # 4. Validate file extension
        filename = key.split("/")[-1]
        extension = os.path.splitext(filename)[1].lower()

        if extension not in ALLOWED_EXTENSIONS:
            raise ValueError("Unsupported document format")

        # 5. Check whether actual file exists in S3
        try:
            response = s3.head_object(
                Bucket=bucket,
                Key=key
            )

        except ClientError as error:
            error_code = error.response["Error"]["Code"]

            if error_code in ["404", "NoSuchKey", "NotFound"]:
                raise ValueError(
                    f"Document does not exist in S3: {key}"
                )

            raise

        # 6. Get actual file size from S3
        actual_size = response["ContentLength"]

        if actual_size <= 0:
            raise ValueError("Document is empty")

        max_size = MAX_FILE_SIZE_MB * 1024 * 1024

        if actual_size > max_size:
            raise ValueError("Document exceeds 10 MB limit")

        # 7. Return successful validation
        return {
            "status": "SUCCESS",
            "message": "Document exists and validation successful",
            "bucket": bucket,
            "inputKey": key,
            "fileName": filename,
            "fileExtension": extension,
            "fileSize": actual_size,
            "stagingPrefix": "staging/",
            "outputPrefix": "output/"
        }

    except ValueError as error:
        raise ValueError(str(error))
