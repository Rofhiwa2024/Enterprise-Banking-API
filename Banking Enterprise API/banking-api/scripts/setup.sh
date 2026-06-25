#!/usr/bin/env bash
set -euo pipefail

python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
python -c "from app.database import create_tables; create_tables()"
echo "Setup complete. Run: uvicorn app.main:app --reload"
