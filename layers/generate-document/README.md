
# Generate Document - AWS Lambda Layer

This layer contains the dependencies and font required
by the Generate Document Lambda function.

## Dependencies

- python-docx
- reportlab
- Noto Sans Telugu font

## Runtime

- AWS Lambda Python 3.15
- Linux-compatible dependencies
- Docker-based build

## Font

The layer includes:

NotoSansTelugu.ttf

The font is used to render Telugu text in generated
PDF documents.

Keep the font's OFL license and attribution information
with the font asset.

## Build Instructions

### Prerequisites

- Docker Desktop installed and running
- AWS Lambda Python 3.15 base image
- NotoSansTelugu.ttf placed in this directory

### Build

Run:

```bash
build-layer.bat
```

The script:

1. Creates a Python dependency directory.
2. Installs python-docx and reportlab.
3. Copies the Telugu font.
4. Packages both directories into one ZIP.

Output:

```text
generate-document-layer.zip
```

## Expected ZIP Structure

```text
generate-document-layer.zip
├── python/
│   ├── docx/
│   ├── reportlab/
│   ├── lxml/
│   └── dependencies...
└── fonts/
    └── NotoSansTelugu.ttf
```

## Attach Layer to Lambda

1. Open AWS Lambda.
2. Select GenerateDocument.
3. Open Layers.
4. Select Add a layer.
5. Upload generate-document-layer.zip.
6. Save the configuration.

## Font Configuration

The Lambda function must reference:

```python
FONT_PATH = "/opt/fonts/NotoSansTelugu.ttf"
```

AWS Lambda extracts layer files under `/opt`.

Python dependencies are available through `/opt/python`.

## Important Notes

- Use the same runtime and CPU architecture as the Lambda function.
- Test Telugu PDF output visually to verify correct glyph shaping.
- DOCX files specify the Telugu font but do not embed it.
  The receiving system may need the font installed.
