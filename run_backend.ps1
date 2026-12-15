$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\backend"
if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    python -m venv .venv
}
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\uvicorn.exe app.galla_api:app --host 127.0.0.1 --port 8000 --reload --reload-dir app
