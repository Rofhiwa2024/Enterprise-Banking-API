#!/usr/bin/env bash
set -euo pipefail

python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
if [[ ! -f .env ]]; then
    cp .env.example .env
fi
python -c "from app.database import create_tables; create_tables()"
echo "Set SECRET_KEY in .env before starting the API."
echo "Generate one with: python -c 'import secrets; print(secrets.token_urlsafe(48))'"
echo "Then run: uvicorn app.main:app --reload"
