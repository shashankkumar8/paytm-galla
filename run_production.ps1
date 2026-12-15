$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\frontend"
if (-not (Test-Path ".\node_modules")) {
    npm install
}
npm run build

Set-Location "$PSScriptRoot\backend"
if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    python -m venv .venv
}
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\pytest.exe -v
Write-Host "Launching unified single-origin Paytm Galla Autopilot v5.0 on http://127.0.0.1:8000 ..."
.\.venv\Scripts\uvicorn.exe app.galla_api:app --host 127.0.0.1 --port 8000
