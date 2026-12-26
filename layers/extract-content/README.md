
# Extract Content - AWS Lambda Layer

This layer contains the Python dependencies required by the
Extract Content Lambda function.

## Dependencies

- pypdf
- python-docx

## Runtime

- AWS Lambda Python 3.15
- Linux-compatible dependencies
- Docker-based build

## Build Instructions

### Prerequisites

- Docker Desktop installed
- Docker Desktop running in Linux container mode
- AWS Lambda Python 3.15 base image

### Build

Open a terminal in this directory:

```bash
build-layer.bat
```

The script installs dependencies into the `python/`
directory and packages them into:

```text
extract-content-layer.zip
```

## Expected ZIP Structure

```text
extract-content-layer.zip
└── python/
    ├── pypdf/
    ├── docx/
    ├── lxml/
    ├── typing_extensions.py
    └── other dependencies
```

## Attach Layer to Lambda

1. Open AWS Lambda.
2. Select `extract-content`.
3. Open Layers.
4. Select Add a layer.
5. Choose Upload a .zip file.
6. Upload `extract-content-layer.zip`.
7. Save the layer configuration.

## Important Notes

- The layer is intended for text-based PDFs.
- Scanned PDFs require an OCR service such as Amazon Textract.
- Build the layer for the same Python runtime and
  CPU architecture configured in Lambda.
