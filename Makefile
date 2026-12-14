.PHONY: up up-search down logs ps pull-model test lint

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
	pytest -q

lint:
	ruff check app tests
