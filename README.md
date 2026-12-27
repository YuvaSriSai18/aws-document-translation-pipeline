# Architecture Overview

## 1. Introduction

The **AWS Document Translation Pipeline** is a serverless document processing solution that automatically translates English documents into Telugu using Amazon Web Services (AWS).

The system is designed to simplify document translation by automating document validation, text extraction, language translation, and translated document generation.

When a user uploads a supported document to an Amazon S3 input folder, an event-driven workflow is triggered automatically. AWS Step Functions orchestrates the processing stages, while AWS Lambda functions handle individual operations.

The translated document is finally stored in a dedicated Amazon S3 output folder.

## 2. Architecture Diagram

![AWS Document Translation Pipeline Architecture](architecture/AWS-Document-Translation-Workflow.png)

**Architecture source:** [Editable draw.io diagram](architecture/aws-pipeline-architecture.drawio)

## 3. AWS Services Used

| AWS Service | Responsibility |
|---|---|
| Amazon S3 | Stores input documents, intermediate files, and translated output documents. |
| Amazon EventBridge | Detects new document uploads and triggers the workflow. |
| AWS Step Functions | Orchestrates the document translation workflow. |
| AWS Lambda | Executes document validation, extraction, translation, and generation. |
| Amazon Translate | Translates extracted English text into Telugu. |
| Amazon CloudWatch | Provides execution logs and monitoring information. |
| AWS IAM | Controls permissions between AWS services. |

## 4. High-Level Workflow

The pipeline follows an event-driven architecture with sequential processing stages.

### Step 1: Document Upload

Users upload supported documents into the Amazon S3 `input/` prefix.

Supported document formats:

- PDF
- DOCX
- TXT

The uploaded document becomes the starting point for the automated workflow.

### Step 2: EventBridge Trigger

Amazon EventBridge monitors S3 object creation events.

The configured event rule filters uploads based on:

- Event source: `aws.s3`
- Event type: `Object Created`
- Target bucket: `document-translation-demo`
- Object key prefix: `input/`

When a matching upload event occurs, EventBridge starts the Step Functions state machine.

### Step 3: Step Functions Orchestration

AWS Step Functions manages the execution sequence and coordinates the four Lambda functions.

The workflow executes the following stages:

1. Validate Document
2. Extract Content
3. Translate Content
4. Generate Document

Each stage receives the required information from the preceding stage.

If a processing stage fails, the workflow records the failure in its execution history. Retry and error-handling behavior can be configured in the state machine definition.

### Step 4: Document Validation

**Lambda Function:** `validate-document`

This function validates the uploaded document before processing.

Responsibilities:

- Verify the S3 bucket and object key.
- Check whether the file extension is supported.
- Validate the document size.
- Verify that the uploaded object exists using S3 metadata.
- Reject unsupported or invalid documents.

Supported formats are PDF, DOCX, and TXT.

### Step 5: Content Extraction

**Lambda Function:** `extract-content`

This function retrieves the original document from S3 and extracts its textual content.

Technologies used:

- `pypdf` – PDF text extraction.
- `python-docx` – DOCX text extraction.
- Python file handling – TXT extraction.

The extracted English content is stored in:

`staging/extracted/`

The extracted text is saved as a TXT file for the subsequent translation stage.

Note: Image-based or scanned PDFs require OCR functionality, which is not included in the current extraction implementation.

### Step 6: Content Translation

**Lambda Function:** `translate-content`

This function retrieves the extracted English text and sends it to Amazon Translate.

Translation configuration:

- Source language: English (`en`)
- Target language: Telugu (`te`)
- AWS service: Amazon Translate
- API operation: `TranslateText`

For larger documents, the text is divided into smaller UTF-8-safe chunks to remain within the API request size limit.

The translated Telugu text is stored in:

`staging/translated/`

This stage uses synchronous Amazon Translate API requests rather than asynchronous batch translation jobs.

### Step 7: Document Generation

**Lambda Function:** `GenerateDocument`

This function retrieves the translated Telugu text and generates the final translated document.

Supported output formats:

- PDF
- DOCX
- TXT

Technologies used:

- `ReportLab` – PDF generation.
- `python-docx` – Word document generation.
- Python file handling – TXT generation.
- Noto Sans Telugu font – Telugu font support for PDF generation.

The final translated document is stored in:

`output/`

The original document format is preserved when generating the output.

### Step 8: Monitoring and Logging

Amazon CloudWatch collects Lambda execution logs and provides visibility into processing errors.

AWS Step Functions also maintains execution history, allowing individual workflow stages to be inspected.

These services help identify failures and troubleshoot document processing issues.

## 5. S3 Storage Structure

The pipeline uses a structured S3 folder organization to separate original documents, intermediate processing files, and final outputs.

```text
document-translation-demo/
│
├── input/
│   └── original-document.pdf
│
├── staging/
│   ├── extracted/
│   │   └── original-document.txt
│   │
│   └── translated/
│       └── original-document.txt
│
└── output/
    └── original-document.pdf
```

| S3 Prefix | Purpose |
|---|---|
| `input/` | Stores original uploaded documents. |
| `staging/extracted/` | Stores extracted English text. |
| `staging/translated/` | Stores translated Telugu text. |
| `output/` | Stores final translated documents. |

The EventBridge rule only matches objects under the `input/` prefix. This prevents intermediate and final document uploads from triggering additional workflow executions.

## 6. IAM and Security Architecture

AWS IAM controls communication and permissions between the services.

The architecture uses separate service execution roles and permission policies.

### Lambda Execution Roles

Each Lambda function receives the permissions required for its operation.

Examples include:

- S3 object read and write permissions.
- Amazon Translate access for the translation function.
- CloudWatch Logs permissions.

### Step Functions Execution Role

The Step Functions execution role has permission to invoke the four Lambda functions.

### EventBridge Target Role

The EventBridge target role has permission to start the configured Step Functions state machine.

### Trust Relationships

The service roles use trust policies that allow the corresponding AWS services to assume them:

- `lambda.amazonaws.com`
- `states.amazonaws.com`
- `events.amazonaws.com`

Permissions should follow the principle of least privilege.

## 7. Technology Stack

| Category | Technology |
|---|---|
| Cloud Platform | Amazon Web Services |
| Storage | Amazon S3 |
| Event-Driven Integration | Amazon EventBridge |
| Workflow Orchestration | AWS Step Functions |
| Serverless Compute | AWS Lambda |
| Language Translation | Amazon Translate |
| Monitoring | Amazon CloudWatch |
| Access Management | AWS IAM |
| Programming Language | Python |
| PDF Processing | pypdf, ReportLab |
| DOCX Processing | python-docx |
| Telugu Font | Noto Sans Telugu |
| Testing | Python, pytest, AWS IAM Access Analyzer |

## 8. Design Considerations

### Serverless Architecture

The pipeline uses managed AWS services, avoiding the need to maintain dedicated application servers.

### Modular Processing

Each Lambda function handles a specific responsibility, making the pipeline easier to maintain, test, and troubleshoot.

### Event-Driven Execution

Document processing starts automatically when a matching document is uploaded to S3.

### Intermediate Storage

Extracted and translated content is stored separately, making intermediate processing results easier to inspect and debug.

### Extensibility

The architecture can be extended to support additional languages, document formats, OCR processing, and more advanced document workflows.

## 9. Current Implementation Scope and Limitations

The current implementation supports:

- English-to-Telugu document translation.
- PDF, DOCX, and TXT input formats.
- PDF, DOCX, and TXT output formats.
- Automatic workflow initiation through S3 and EventBridge.
- Sequential Lambda execution through Step Functions.
- Intermediate storage of extracted and translated content.

Current limitations:

- Scanned PDF documents require an additional OCR service.
- Translation quality and formatting should be manually verified for important documents.
- Telugu PDF character shaping must be visually validated.
- Translation chunking can affect sentence context across chunk boundaries.
- The current implementation focuses on English-to-Telugu translation.

## 10. Conclusion

The AWS Document Translation Pipeline demonstrates how serverless and event-driven AWS services can be integrated to automate document translation.

By combining Amazon S3, EventBridge, Step Functions, Lambda, and Amazon Translate, the solution provides a modular and automated document processing workflow.

The architecture separates individual processing responsibilities while maintaining a clear execution flow from document upload to final translated document generation.