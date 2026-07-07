COMPOSE = docker compose
PYTHON = /usr/local/bin/python3

.PHONY: up down migrate test lint load-test

up:
	$(COMPOSE) up --build

down:
	$(COMPOSE) down -v

migrate:
	$(PYTHON) -m alembic upgrade head

test:
	$(PYTHON) -m pytest

lint:
	$(PYTHON) -m ruff check .

load-test:
	locust -f load_test/locustfile.py --headless -u 1 -r 1 -t 2m --host http://localhost:8080
