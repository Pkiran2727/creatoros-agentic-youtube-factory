.PHONY: up up-search down logs ps pull-model test lint typecheck security build

up:
	docker compose up -d --build

up-search:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f --tail=150

ps:
	docker compose ps

pull-model:
	./scripts/pull_models.sh

test:
	uv run --extra dev pytest -q --cov=app --cov-report=term-missing

lint:
	uv run --extra dev ruff check app tests

typecheck:
	uv run --extra dev mypy app

security:
	uv run --with pip-audit pip-audit

build:
	docker compose build
