install:
	pip install -r requirements.txt

test:
	pytest -q

lint:
	flake8 app tests

format:
	black app tests

run:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

build:
	docker build -t enterprise-banking-api .

deploy:
	docker compose -f docker-compose.prod.yml up -d --build
