$ErrorActionPreference = 'Stop'
python -m venv .venv
. .\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env -Force
python -c "from app.database import create_tables; create_tables()"
Write-Host "Setup complete. Run: uvicorn app.main:app --reload"
