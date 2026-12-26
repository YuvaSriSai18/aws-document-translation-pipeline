
@echo off
setlocal

echo ==========================================
echo Building Extract Content Lambda Layer
echo ==========================================

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..\..") do set "ROOT_DIR=%%~fI"

docker info >nul 2>&1
if errorlevel 1 (
    echo ERROR: Docker is not running.
    exit /b 1
)

if not exist "%ROOT_DIR%\lambdas\extract-content\requirements.txt" (
    echo ERROR: requirements.txt not found.
    exit /b 1
)

if exist "%SCRIPT_DIR%build" rmdir /s /q "%SCRIPT_DIR%build"
if exist "%SCRIPT_DIR%extract-content-layer.zip" del "%SCRIPT_DIR%extract-content-layer.zip"

mkdir "%SCRIPT_DIR%build\python"

echo Installing dependencies...

docker run --rm ^
    -v "%ROOT_DIR%:/var/task" ^
    -w /var/task ^
    public.ecr.aws/lambda/python:3.15 ^
    /bin/bash -c "python -m pip install -r lambdas/extract-content/requirements.txt -t layers/extract-content/build/python && cd layers/extract-content/build && zip -qr ../extract-content-layer.zip python"

if errorlevel 1 (
    echo ERROR: Layer build failed.
    exit /b 1
)

echo.
echo SUCCESS: extract-content-layer.zip created.
echo Location: %SCRIPT_DIR%extract-content-layer.zip

endlocal
