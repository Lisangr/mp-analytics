# MP Analytics — DX commands
# Требуется: Docker + Compose v2, для lint/test/e2e — Node.js 20+ и Python 3.11+
# (либо запуск внутри контейнеров: make backend-sh / см. README).

COMPOSE := docker compose
BACKEND_C := $(COMPOSE) exec backend

.PHONY: up down restart logs lint format typecheck test e2e migrate revision backup ps

up:            ## Поднять весь стек (dev)
	$(COMPOSE) up -d --build

down:          ## Остановить стек
	$(COMPOSE) down

restart:       ## Пересобрать и перезапустить backend+web
	$(COMPOSE) up -d --build backend web

logs:          ## Логи всех сервисов
	$(COMPOSE) logs -f

lint:          ## Ruff + ESLint
	cd backend && ruff check . && ruff format --check .
	cd frontend && npm run lint

format:        ## Автоформатирование Python-кода
	cd backend && ruff format . && ruff check . --fix

typecheck:     ## mypy strict + tsc
	cd backend && mypy app
	cd frontend && npx tsc --noEmit

test:          ## pytest (backend) + vitest (frontend)
	cd backend && python -m pytest -q
	cd frontend && npm test

e2e:           ## Playwright analytics-тесты (нужен поднятый стек: make up)
	cd frontend && npx playwright test

migrate:       ## Применить миграции Alembic в контейнере
	$(BACKEND_C) alembic upgrade head

revision:      ## Новая миграция: make revision msg="add index"
	$(BACKEND_C) alembic revision --autogenerate -m "$(msg)"

seed:          ## Сидинг демо-данных (идемпотентно; --force для перезаписи)
	$(BACKEND_C) python -m app.seed $(args)

backup:        ## Бэкап PostgreSQL -> ./backups (ротация 7д/4нед)
	./infra/scripts/backup-pg.sh

ps:            ## Статус контейнеров
	$(COMPOSE) ps
