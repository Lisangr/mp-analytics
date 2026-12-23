# MP Analytics

[![CI/CD](https://github.com/Lisangr/mp-analytics/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/Lisangr/mp-analytics/actions/workflows/ci-cd.yml)

Аналитика продаж и прибыли на маркетплейсах (Ozon / Wildberries): нормализованный
учёт товаров, партий, продаж и расходов с FIFO-себестоимостью и финансовой
отчётностью для руководителя.

> Архитектура, модель данных и план развития: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
> Канонический аналитический SQL: [`docs/reporting.sql`](docs/reporting.sql).

## Стек

- **Backend:** FastAPI, async SQLAlchemy 2, PostgreSQL 16, Alembic,
  `api → services → repositories → models`, JSON-логи + `X-Request-ID`,
  `slowapi` (rate-limit), `ruff`, `mypy --strict`, `pytest`.
- **Frontend:** React 18 + TypeScript (`strict`) + Vite, Tailwind CSS,
  `lucide-react`, типизированный `fetch`-клиент (`src/api/client.ts`),
  `eslint`, `tsc --noEmit`, `vitest`, Playwright E2E.
- **Инфра:** `docker compose` (Caddy + backend + db + migrate + seed),
  `Dockerfile.web`, `Makefile`, `infra/scripts/backup-pg.sh`,
  `.github/workflows/ci-cd.yml`, Ansible для подготовки VPS.

## Архитектура

```mermaid
flowchart LR
    subgraph Sources["Внешние источники"]
        Ozon["Ozon Seller API"]
        WB["Wildberries API"]
        Manual["Ручной ввод / 1С / Excel"]
    end

    subgraph Integration["Слой интеграций (адаптеры)"]
        OzonAd["OzonAdapter<br/>(cursor + retry + rate-limit)"]
        WBAd["WBAdapter<br/>(cursor + retry + rate-limit)"]
        Raw[("raw_marketplace_events<br/>JSONB + payload_hash")]
    end

    subgraph Core["Ядро (FastAPI modular monolith)"]
        Cat["Catalog / SKU Mapping"]
        Inv["Inventory & FIFO Engine"]
        Fin["Financial Ledger & Expenses"]
        Rep["Analytics / Reporting API"]
    end

    subgraph DB["PostgreSQL 16"]
        CoreDB[("products, marketplace_listings,<br/>stock_batches, sales,<br/>fifo_allocations, expenses")]
        Views[("Read-only SQL Views<br/>/ MatViews")]
    end

    subgraph UI["Клиент"]
        SPA["Web Dashboard<br/>(React + TS + Tailwind)"]
    end

    subgraph Future["Будущие модули (без переделки ядра)"]
        Auto["Алерты и автоматизация<br/>(Transactional Outbox)"]
        Plan["Планирование закупок"]
        AI["ИИ-ассистенты и агенты<br/>(Read-only API / MCP / Views)"]
    end

    Ozon --> OzonAd --> Raw
    WB --> WBAd --> Raw
    Manual --> Core
    Raw -->|"идемпотентный upsert + детект ретро-правок"| Cat & Inv & Fin
    Cat & Inv & Fin --> CoreDB
    CoreDB --> Views
    CoreDB --> Rep --> SPA
    CoreDB -.->|"доменные события"| Auto & Plan
    Views -.->|"read-only доступ"| AI
```

### Модель данных

```mermaid
erDiagram
    PRODUCTS ||--o{ MARKETPLACE_LISTINGS : "has SKU on"
    PRODUCTS ||--o{ STOCK_BATCHES : "purchased in"
    PRODUCTS ||--o{ SALES : "sold / returned as"
    PRODUCTS ||--o{ EXPENSES : "incurs"
    STOCK_BATCHES ||--o{ FIFO_ALLOCATIONS : "consumed by"
    SALES ||--o{ FIFO_ALLOCATIONS : "costed via"
    SALES ||--o{ EXPENSES : "associated with"

    PRODUCTS {
        bigint id PK
        varchar internal_sku UK
        varchar name
        timestamptz created_at
    }
    MARKETPLACE_LISTINGS {
        bigint id PK
        bigint product_id FK
        varchar marketplace "ozon | wb"
        varchar external_sku "offer_id / nmId / barcode"
        varchar external_id "product_id / chrtId"
    }
    RAW_MARKETPLACE_EVENTS {
        bigint id PK
        varchar marketplace
        varchar external_event_id UK
        char payload_hash "SHA-256"
        jsonb payload
        timestamptz fetched_at
    }
    STOCK_BATCHES {
        bigint id PK
        bigint product_id FK
        date received_at
        int quantity
        bigint unit_cost_kop "BIGINT копейки"
        varchar source_doc
    }
    SALES {
        bigint id PK
        bigint product_id FK
        varchar marketplace "ozon | wb"
        varchar op_type "sale | return"
        date sold_at
        int quantity
        bigint unit_price_kop "BIGINT копейки"
        varchar external_op_id UK "NULL для ручных"
    }
    FIFO_ALLOCATIONS {
        bigint id PK
        bigint sale_id FK
        bigint batch_id FK
        int quantity
        bigint unit_cost_kop "snapshot цены партии"
    }
    EXPENSES {
        bigint id PK
        bigint sale_id FK "NULL для общих расходов"
        bigint product_id FK
        varchar marketplace
        varchar category "commission | logistics | ads | storage | other"
        date incurred_at
        bigint amount_kop "BIGINT копейки"
        varchar external_id UK "NULL для ручных"
    }
```

## Быстрый старт (Docker Compose)

```bash
cp .env.example .env   # при необходимости поправьте порты
docker compose up -d --build
```

- Приложение: http://localhost (или `${WEB_PORT}`)
- API health: http://localhost:${API_PORT:-8000}/api/health
- API docs: http://localhost:${API_PORT:-8000}/api/docs

Цепочка старта: `db (healthy) → migrate → seed → backend → web`.
Демо-датасет (эталонные цифры ниже) заливается автоматически сервисом `seed`;
сброс в любой момент — кнопка «Сбросить демо» в UI или `POST /api/demo/reset`.

## Локальная разработка (без Docker для кода)

Требования: Python 3.11+, Node.js 20+, PostgreSQL 16 (можно из compose: `docker compose up -d db`).

```bash
# Backend
cd backend
python -m venv .venv && . .venv/Scripts/activate   # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
export DATABASE_URL=postgresql+asyncpg://app:app_secret_password@localhost:5432/mp_analytics
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload --port 8000

# Frontend (в другом терминале)
cd frontend
npm ci
npm run dev        # Vite на :5173, /api проксируется на :8000
```

## Эталонные цифры (seed-датасет 2026)

| Показатель | Значение |
|---|---|
| Закуплено | 680 000 коп (6 800 ₽, 9 шт) |
| Выручка | 690 000 коп (6 900 ₽) |
| FIFO COGS | 400 000 коп (4 000 ₽) |
| Расходы | 129 000 коп (1 290 ₽): комиссия 690 / логистика 270 / реклама 330 ₽ |
| Прибыль | 161 000 коп (1 610 ₽), маржа 23,33 % |
| Остатки на 07.12 | 4 шт / 280 000 коп (2 800 ₽) |

Инвариант: `Закуплено == COGS + Остатки`. Разбивки: Товар А — прибыль 850 ₽
(18,89 %), Товар Б — 760 ₽ (31,67 %); Ozon — 1 410 ₽ (26,11 %), WB — 200 ₽ (13,33 %).

## DX-команды (Makefile)

| Команда | Что делает |
|---|---|
| `make up` / `make down` | поднять / остановить стек |
| `make lint` | ruff + eslint |
| `make typecheck` | mypy strict + tsc |
| `make test` | pytest + vitest |
| `make e2e` | Playwright (нужен поднятый стек) |
| `make backup` | pg_dump в `./backups` (ротация 7д/4нед) |

## Конфигурация (.env)

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `COMPOSE_PROJECT_NAME` | `mp-analytics` | префикс контейнеров и volumes |
| `SITE_ADDRESS` | `:80` | адрес для Caddy (`:80` — HTTP без TLS) |
| `WEB_PORT` | `80` | порт публикации web (можно `127.0.0.1:8081`) |
| `WEB_TLS_PORT` | `443` | порт публикации TLS web |
| `API_PORT` | `8000` | порт публикации backend (можно `127.0.0.1:8001`) |
| `RATE_LIMIT_ENABLED` | `true` | slowapi rate-limit; `false` для pytest/E2E |
| `SENTRY_DSN` | — | опционально, backend |
| `IMAGE_TAG` | `latest` | prod: тег образов из CI (`sha-<7>`) |

Деплой рядом с другим сайтом на одном VPS: задайте `SITE_ADDRESS=:80`,
`WEB_PORT=127.0.0.1:8081`, `WEB_TLS_PORT=127.0.0.1:8443`,
`API_PORT=127.0.0.1:8001` — порты не пересекутся с основным сайтом.

## Структура

```
backend/    FastAPI-приложение (app/api → services → repositories → models)
frontend/   React SPA (components/, api/client.ts, lib/formatters.ts)
infra/      ansible (VPS), scripts (backup/restore), monitoring (опционально)
docs/       ARCHITECTURE.md — контракт архитектуры, reporting.sql — канонический SQL
data/       монтируется в backend как /app/data (ro)
```

## CI/CD

`.github/workflows/ci-cd.yml`: lint → typecheck → `alembic upgrade head` +
seed → `pytest` / `vitest` → Playwright E2E (`analytics.spec.ts`, стек
поднимается с `RATE_LIMIT_ENABLED=false`) → сборка образов в GHCR
(`ghcr.io/lisangr/mp-analytics-*`, тег `sha-<7>`) → Trivy → deploy по SSH
на VPS с healthcheck и auto-rollback.

Deploy-job защищён условием `vars.DEPLOY_ENABLED == 'true'` — пока переменная
не задана, CI полностью зелёный без VPS-секретов.

### Подготовка VPS к первому деплою

1. **GHCR:** после первого push пакеты `ghcr.io/lisangr/mp-analytics-*`
   создаются **private**. Либо сделайте их public (Packages → Settings),
   либо на VPS выполните `docker login ghcr.io` с PAT (`read:packages`).
2. **Внешняя сеть proxy:** prod-стек не публикует порты — к `web`
   (Caddy :80) обращается reverse-proxy на хосте. Создайте сеть и
   направьте на неё upstream:
   ```bash
   docker network create proxy
   # nginx: proxy_pass http://<container>:80  или  Caddy: reverse_proxy mp-analytics-web-1:80
   ```
3. **`.env` в `/opt/mp-analytics`** (создаётся Ansible-ролью `app`;
   CI-деплой дописывает только `IMAGE_TAG`):
   ```dotenv
   COMPOSE_PROJECT_NAME=mp-analytics
   SITE_ADDRESS=:80            # или домен, если TLS терминирует внутренний Caddy
   POSTGRES_PASSWORD=<сильный пароль, openssl rand -hex 24>
   PROXY_NETWORK=proxy
   IMAGE_TAG=latest            # далее перезаписывается CI на sha-<7>
   ```
   Ansible: `POSTGRES_PASSWORD=... ansible-playbook infra/ansible/playbook.yml`
   (пароль берётся из env, в репозиторий не коммитится).

Требуемые secrets/vars репозитория для деплоя: `DEPLOY_ENABLED=true`,
`VPS_HOST`, `VPS_USER`, `VPS_PORT`, `VPS_SSH_KEY`, `VPS_KNOWN_HOSTS`,
`SITE_URL`, опционально `APP_DIR`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`,
`SENTRY_DSN`, `VITE_SENTRY_DSN`.

## Ограничения MVP и следующие шаги

- **MVP:** данные вносятся вручную через UI (поступления/продажи) и seed;
  реальные API Ozon/WB не подключены, авторизации нет. Возвраты
  (`op_type='return'`) зарезервированы в схеме, но FIFO их не поддерживает
  (`NotImplementedError`). Налоги и косвенные расходы не учитываются.
- **Следующие шаги** (по `docs/ARCHITECTURE.md` §2): адаптеры
  `MarketplaceAdapter` + `raw_marketplace_events`-конвейер, идемпотентная
  синхронизация со скользящим окном, возвраты/корректировки, закрытие
  финпериодов, аллокация общих расходов, read-only витрины для ИИ-агентов.
- `docker-compose.monitoring.yml` — опциональный стек наблюдаемости
  (Prometheus/Grafana), по умолчанию не поднимается.
