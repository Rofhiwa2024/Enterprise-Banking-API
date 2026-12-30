$ErrorActionPreference = 'Stop'
python -m venv .venv
. .\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
if (!(Test-Path .env)) {
    Copy-Item .env.example .env
}
python -c "from app.database import create_tables; create_tables()"
Write-Host "Set SECRET_KEY in .env before starting the API."
Write-Host "Generate one with: python -c 'import secrets; print(secrets.token_urlsafe(48))'"
Write-Host "Then run: uvicorn app.main:app --reload"
