@echo off
setlocal

REM Local document pipeline runner.
REM Automatically exports the active AWS CLI credentials to the Python process.
REM No credentials are written to a file or printed.

set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..\..") do set "PROJECT_ROOT=%%~fI"

set "PYTHON_SCRIPT=%SCRIPT_DIR%local_pipeline_test.py"
set "INPUT_FILE=%PROJECT_ROOT%\samples\sample.pdf"
set "OUTPUT_DIR=%PROJECT_ROOT%\samples\output"
set "TELUGU_FONT=%PROJECT_ROOT%\layers\generate-document\NotoSansTelugu.ttf"

echo ==========================================
echo   LOCAL DOCUMENT PIPELINE TEST
echo ==========================================

if not exist "%PYTHON_SCRIPT%" (
    echo [ERROR] Python script not found:
    echo         %PYTHON_SCRIPT%
    goto :failed
)

if not exist "%INPUT_FILE%" (
    echo [ERROR] Sample input not found:
    echo         %INPUT_FILE%
    echo Update INPUT_FILE in this BAT file if your sample has a different name.
    goto :failed
)

if not exist "%TELUGU_FONT%" (
    echo [ERROR] Telugu font not found:
    echo         %TELUGU_FONT%
    goto :failed
)

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python was not found on PATH.
    echo Activate your virtual environment and try again.
    goto :failed
)

where aws >nul 2>nul
if errorlevel 1 (
    echo [ERROR] AWS CLI was not found.
    echo Install AWS CLI v2, then reopen your terminal.
    goto :failed
)

if not exist "%OUTPUT_DIR%" mkdir "%OUTPUT_DIR%"

echo.
echo Checking AWS CLI credentials...

REM PowerShell obtains credentials through the AWS CLI credential chain,
REM sets them only in the child Python process environment, and runs the test.
REM Secrets are never echoed or saved to disk.
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ErrorActionPreference = 'Stop';" ^
  "try {" ^
  "  $raw = & aws configure export-credentials --format process 2>$null;" ^
  "  if ($LASTEXITCODE -ne 0 -or -not $raw) { throw 'AWS_CREDENTIALS_UNAVAILABLE' }" ^
  "  $c = ($raw -join [Environment]::NewLine) | ConvertFrom-Json;" ^
  "  if (-not $c.AccessKeyId -or -not $c.SecretAccessKey) { throw 'AWS_CREDENTIALS_UNAVAILABLE' }" ^
  "  $env:AWS_ACCESS_KEY_ID = $c.AccessKeyId;" ^
  "  $env:AWS_SECRET_ACCESS_KEY = $c.SecretAccessKey;" ^
  "  if ($c.SessionToken) { $env:AWS_SESSION_TOKEN = $c.SessionToken } else { Remove-Item Env:AWS_SESSION_TOKEN -ErrorAction SilentlyContinue }" ^
  "  $env:AWS_DEFAULT_REGION = 'us-east-1';" ^
  "  Write-Host '[PASS] AWS CLI credentials found. Starting local pipeline...';" ^
  "  & python '%PYTHON_SCRIPT%' '%INPUT_FILE%' --region us-east-1 --output-dir '%OUTPUT_DIR%' --font '%TELUGU_FONT%';" ^
  "  exit $LASTEXITCODE;" ^
  "} catch {" ^
  "  if ($_.Exception.Message -eq 'AWS_CREDENTIALS_UNAVAILABLE') {" ^
  "    Write-Host '[ERROR] No usable AWS CLI credentials were found.' -ForegroundColor Red;" ^
  "    Write-Host 'If you use AWS CLI login, run: aws login';" ^
  "    Write-Host 'If you use IAM Identity Center (SSO), run: aws sso login --profile YOUR_PROFILE';" ^
  "    Write-Host 'Then rerun this BAT file.';" ^
  "    exit 2;" ^
  "  }" ^
  "  Write-Host ('[ERROR] ' + $_.Exception.Message) -ForegroundColor Red;" ^
  "  exit 1;" ^
  "}"

set "EXIT_CODE=%ERRORLEVEL%"
echo.
if "%EXIT_CODE%"=="0" (
    echo [SUCCESS] Pipeline test completed.
    echo Check generated files in:
    echo %OUTPUT_DIR%
) else (
    echo [FAILED] Pipeline test returned exit code %EXIT_CODE%.
)

echo.
pause
exit /b %EXIT_CODE%

:failed
echo.
pause
exit /b 1
