$ErrorActionPreference = "Stop"
if (Get-Command docker -ErrorAction SilentlyContinue) {
    docker compose up --build
} else {
    Write-Host "Docker not found; starting local FastAPI server with .venv..."
    $env:PYTHONPATH = "backend"
    .\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
}
