# PowerShell startup helper for local development on Windows
$ErrorActionPreference = "Stop"
$env:PYTHONPATH = (Get-Location).Path

Write-Host "Starting SpecSage AI FastAPI backend on http://127.0.0.1:8000 ..."
Start-Process -FilePath ".\.venv\Scripts\python.exe" -ArgumentList "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000" -NoNewWindow

Write-Host "Starting SpecSage AI Streamlit frontend on http://127.0.0.1:8501 ..."
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501
