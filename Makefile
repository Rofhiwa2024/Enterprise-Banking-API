install:
	pip install -r requirements.txt

test:
	pytest -q

lint:
	flake8 app tests pipelines

format:
	black app tests pipelines

run:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

export:
	python -m pipelines.cli export --format jsonl --output-dir data/exports

export-csv:
	python -m pipelines.cli export --format csv --output-dir data/exports

reconcile:
	python -m pipelines.cli reconcile --report data/reconciliation.json

build:
	docker build -t enterprise-banking-api .

deploy:
	docker compose -f docker-compose.prod.yml up -d --build
