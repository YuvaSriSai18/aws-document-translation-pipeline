
@echo off
setlocal

echo ==========================================
echo Building Generate Document Lambda Layer
echo ==========================================

REM Find repository root
set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..\..") do set "ROOT_DIR=%%~fI"

REM Check Docker
docker info >nul 2>&1
if errorlevel 1 (
    echo ERROR: Docker is not running.
    exit /b 1
)

REM Check requirements and font
if not exist "%ROOT_DIR%\lambdas\generate-document\requirements.txt" (
    echo ERROR: requirements.txt not found.
    exit /b 1
)

if not exist "%SCRIPT_DIR%NotoSansTelugu.ttf" (
    echo ERROR: NotoSansTelugu.ttf not found.
    echo Place the font file beside this script.
    exit /b 1
)

REM Clean previous build
if exist "%SCRIPT_DIR%build" rmdir /s /q "%SCRIPT_DIR%build"
if exist "%SCRIPT_DIR%generate-document-layer.zip" del "%SCRIPT_DIR%generate-document-layer.zip"

mkdir "%SCRIPT_DIR%build\python"
mkdir "%SCRIPT_DIR%build\fonts"

REM Copy Telugu font
copy "%SCRIPT_DIR%NotoSansTelugu.ttf" "%SCRIPT_DIR%build\fonts\NotoSansTelugu.ttf" >nul

echo Installing Python dependencies...

docker run --rm ^
    -v "%ROOT_DIR%:/var/task" ^
    -w /var/task ^
    public.ecr.aws/lambda/python:3.15 ^
    /bin/bash -c "python -m pip install -r lambdas/generate-document/requirements.txt -t layers/generate-document/build/python && cd layers/generate-document/build && zip -qr ../generate-document-layer.zip python fonts"

if errorlevel 1 (
    echo ERROR: Layer build failed.
    exit /b 1
)

echo.
echo ==========================================
echo Generate Document Layer created!
echo ==========================================
echo Output: %SCRIPT_DIR%generate-document-layer.zip

endlocal
