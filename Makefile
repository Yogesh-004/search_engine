.RECIPEPREFIX = >

PY ?= python
COMPOSE ?= docker compose

.PHONY: help dev-up dev-down dev-build logs ps migrate seed test lint check down clean frontend-install frontend-dev

help:
>	@echo "dev-up        - build and start the full stack"
>	@echo "dev-down      - stop the full stack"
>	@echo "dev-build     - build images only"
>	@echo "logs [svc]    - tail logs (default: all)"
>	@echo "ps            - list running containers"
>	@echo "migrate       - run alembic upgrade head"
>	@echo "seed          - seed ATS types, sources, demo data"
>	@echo "test          - run backend unit tests"
>	@echo "lint          - run ruff + type checks"
>	@echo "check         - lint + tests combined"
>	@echo "down          - stop everything and remove volumes (-v flag available)"

dev-up:
>	$(COMPOSE) up -d --build

dev-down:
>	$(COMPOSE) down

dev-build:
>	$(COMPOSE) build

logs:
>	$(COMPOSE) logs -f $(filter-out $@,$(MAKECMDGOALS))

ps:
>	$(COMPOSE) ps

migrate:
>	$(COMPOSE) run --rm api-gateway alembic upgrade head

seed:
>	$(COMPOSE) run --rm api-gateway python /app/scripts/seed.py

test:
>	$(PY) -m pytest tests services -q

lint:
>	ruff check shared services tests scripts

check:
>	ruff check shared services tests scripts && $(PY) -m pytest tests services -q

down:
>	$(COMPOSE) down

clean:
>	$(COMPOSE) down -v

frontend-install:
>	cd frontend && npm install

frontend-dev:
>	cd frontend && npm run dev
