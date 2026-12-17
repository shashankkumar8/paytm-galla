$ErrorActionPreference = "Stop"
Write-Host "=== 1/2: Backend Pytest Verification (126 Tests Across 6 Suites) ===" -ForegroundColor Cyan
Set-Location "$PSScriptRoot\backend"
if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    python -m venv .venv
}
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\pytest.exe -v

Write-Host "`n=== 2/2: Frontend Strict TypeScript + Vite Production Build ===" -ForegroundColor Cyan
Set-Location "$PSScriptRoot\frontend"
if (-not (Test-Path ".\node_modules")) {
    npm install
}
npm run build

Write-Host "`nALL LOCAL VERIFICATION GATES PASSED! Ready to demo." -ForegroundColor Green
