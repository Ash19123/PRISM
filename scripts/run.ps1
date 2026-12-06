# Starts the API (port 8000) and the UI dev server (port 5173).
Set-Location (Split-Path $PSScriptRoot -Parent)
Start-Process .\.venv\Scripts\python.exe -ArgumentList "-m","uvicorn","app.main:app","--app-dir","backend","--port","8000"
Set-Location frontend; npm run dev
