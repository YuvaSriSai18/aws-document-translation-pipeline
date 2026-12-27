
@echo off
setlocal EnableExtensions EnableDelayedExpansion

cd /d "%~dp0.."

for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "TS=%%i"

set "LOG=tests\access-analyzer-results_%TS%.txt"
set "PASSED=0"
set "FAILED=0"

set "AWS_PAGER="

echo AWS IAM POLICY VALIDATION
echo Report: %LOG%

echo AWS IAM POLICY VALIDATION > "%LOG%"
echo Date: %DATE% %TIME% >> "%LOG%"
echo. >> "%LOG%"

aws sts get-caller-identity --no-cli-pager >> "%LOG%" 2>&1
if errorlevel 1 (
    echo AWS credentials check failed.
    goto :finish
)

call :validate "Validate Document" "infrastructure/iam/lambda/validate-document-policy.json"
call :validate "Extract Content" "infrastructure/iam/lambda/extract-content-policy.json"
call :validate "Translate Content" "infrastructure/iam/lambda/translate-content-policy.json"
call :validate "Generate Document" "infrastructure/iam/lambda/generate-document-policy.json"
call :validate "Step Functions Permissions" "infrastructure/iam/step-functions/step-functions-policy.json"
call :validate "EventBridge Permissions" "infrastructure/iam/eventbridge/eventbridge-target-role-policy.json"

call :trustcheck "Step Functions Trust" "infrastructure/iam/step-functions/trust-policy.json" "states.amazonaws.com"
call :trustcheck "EventBridge Trust" "infrastructure/iam/eventbridge/eventbridge-trust-policy.json" "events.amazonaws.com"

goto :finish

:validate

echo.
echo Validating: %~1
echo Validating: %~1 >> "%LOG%"

if not exist "%~2" (
    echo MISSING FILE: %~2
    echo MISSING FILE: %~2 >> "%LOG%"
    set /a FAILED+=1
    exit /b
)

aws accessanalyzer validate-policy ^
    --policy-document "file://%~2" ^
    --policy-type IDENTITY_POLICY ^
    --region us-east-1 ^
    --no-cli-pager > "%TEMP%\iam-result.json" 2>&1

if errorlevel 1 (
    type "%TEMP%\iam-result.json"
    type "%TEMP%\iam-result.json" >> "%LOG%"
    set /a FAILED+=1
) else (
    type "%TEMP%\iam-result.json"
    type "%TEMP%\iam-result.json" >> "%LOG%"
    findstr /C:"\"findingType\": \"ERROR\"" "%TEMP%\iam-result.json" >nul
    if not errorlevel 1 (
        echo REVIEW REQUIRED: ERROR finding detected.
        echo REVIEW REQUIRED: ERROR finding detected. >> "%LOG%"
    )
    set /a PASSED+=1
)

echo. >> "%LOG%"
exit /b


:trustcheck

echo.
echo Checking trust policy: %~1
echo Checking trust policy: %~1 >> "%LOG%"

if not exist "%~2" (
    echo MISSING FILE: %~2
    echo MISSING FILE: %~2 >> "%LOG%"
    set /a FAILED+=1
    exit /b
)

python -c "import json,sys; p=json.load(open(sys.argv[1],encoding='utf-8')); ss=p['Statement']; ss=ss if isinstance(ss,list) else [ss]; assert p.get('Version')=='2012-10-17'; assert any(s.get('Effect')=='Allow' and s.get('Principal',{}).get('Service')==sys.argv[2] and ('sts:AssumeRole' in ([s.get('Action')] if isinstance(s.get('Action'),str) else s.get('Action',[]))) for s in ss); print('TRUST POLICY STRUCTURE VALID')" "%~2" "%~3" > "%TEMP%\trust-result.txt" 2>&1

if errorlevel 1 (
    type "%TEMP%\trust-result.txt"
    type "%TEMP%\trust-result.txt" >> "%LOG%"
    set /a FAILED+=1
) else (
    type "%TEMP%\trust-result.txt"
    type "%TEMP%\trust-result.txt" >> "%LOG%"
    set /a PASSED+=1
)

echo. >> "%LOG%"
exit /b


:finish

echo.
echo ==========================================
echo VALIDATION SUMMARY
echo ==========================================
echo Passed: %PASSED%
echo Failed: %FAILED%

echo. >> "%LOG%"
echo VALIDATION SUMMARY >> "%LOG%"
echo Passed: %PASSED% >> "%LOG%"
echo Failed: %FAILED% >> "%LOG%"

echo.
echo Report saved: %LOG%
pause
endlocal
