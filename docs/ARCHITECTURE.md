# Архитектура, структура данных и эксплуатация (`mp-analytics`)

Документ закрывает **Задание №1** (архитектура и модель данных) и **Задание №3** (развитие и эксплуатация) тестового задания EXPIM.

---

## Часть 1. Архитектура и структура данных (Задание №1)

### 1.1. Общая схема архитектуры

Система проектируется как **модульный монолит** на базе FastAPI + PostgreSQL 16 + React (TypeScript). Единый контур данных позволяет поэтапно подключать новые модули (автоматизация, планирование закупок, ИИ-агенты) без переработки ядра.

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

### 1.2. Модель данных (ER-диаграмма)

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

> Полный исполняемый аналитический запрос сохранён в [`docs/reporting.sql`](./reporting.sql).

### 1.3. Как связаны поступления, товары, продажи и финансы

1. **`products` ↔ `marketplace_listings`:** один внутренний товар (`SKU-A`) маппится на любые внешние идентификаторы Ozon (`offer_id`, `product_id`) и WB (`nmId`, `barcode`, `chrtId`). Все финансовые и складские расчёты ведутся строго по внутреннему `product_id`.
2. **`stock_batches` → `fifo_allocations` ← `sales`:** себестоимость не хранится «одним числом» в продаже и не затирает исходное количество в партии. Таблица `fifo_allocations` фиксирует точную трассировку каждой копейки: какие партии и по какой цене списаны на каждую продажу.
   - Детерминированный порядок: партии `ORDER BY received_at ASC, id ASC`, продажи `ORDER BY sold_at ASC, id ASC`.
   - При добавлении поступления или правке **задним числом** аллокации по затронутому `product_id` пересчитываются в одной транзакции (с блокировкой `SELECT ... FOR UPDATE`). Если в любую промежуточную дату `received_at <= sold_at` возникает дефицит остатка — транзакция откатывается (`HTTP 422`).
   - Балансовый инвариант (проверяется автотестами):
     `Закуплено до D == Списано FIFO до D + Остаток на складе на конец D`.
3. **`expenses` → `sales` / `products`:** комиссии, логистика и реклама привязываются к конкретной продаже (`sale_id`), а нераспределяемые расходы (хранение, штрафы, общие РК) могут храниться с `sale_id IS NULL` и аллоцироваться позже по выбранному правилу (выручке, весу, единицам).
4. **Защита от fan-out в отчётности:** в аналитическом SQL таблицы `fifo_allocations` и `expenses` предварительно агрегируются в отдельные CTE по `sale_id` и только потом соединяются с `sales`. Это исключает умножение строк и двойной подсчёт сумм.

### 1.4. Обоснование ключевых технических решений

- **Деньги в `BIGINT` (копейки):** полное отсутствие ошибок округления `float`. Проценты маржи рассчитываются только на выходе (`revenue == 0 → null`).
- **Сырой слой `raw_marketplace_events`:** ответы API сначала сохраняются «как есть» в JSONB с SHA-256 `payload_hash`. Это даёт аудит, безопасную повторную обработку и точный детект изменений задним числом.
- **Слоистая архитектура (`api → services → repositories → models`):** бизнес-логика FIFO изолирована от FastAPI и легко покрывается тестами и переиспользуется фоновыми задачами.
- **`NullPool` только в тестах (`DB_USE_NULLPOOL=true` в `tests/conftest.py`):** pytest работает в разных event loop (портал `TestClient` / `asyncio.run`), а пул asyncpg привязывает соединения к loop их создания — переиспользование давало зависания и `attached to a different loop`. В проде используется обычный пул: connect на каждый запрос под нагрузкой недопустим.
- **Осознанные ограничения MVP:** возвраты (`op_type = 'return'`) предусмотрены на уровне схемы и SQL, но в UI прототипа создаются только продажи (`sale`); налоги и непрямые общехозяйственные расходы исключены согласно условию задания; добавление новых карточек товаров выполняется через seed/БД (выбор существующих товаров А и Б).

### 1.5. Интеграция с API Ozon и Wildberries

- Общий интерфейс адаптера `MarketplaceAdapter` (`fetch_sales`, `fetch_finance_entries`, `fetch_returns`, `fetch_listings`) с двумя реализациями: `OzonAdapter` и `WBAdapter`.
- Отдельные фоновые воркеры по каждой площадке и кабинету: хранение курсора последней синхронизации, соблюдение rate-limit (`429`), retry с exponential backoff + jitter.
- Двухфазная загрузка: **API → `raw_marketplace_events` → нормализатор → доменные таблицы** в транзакции.
- Скользящее окно перевыгрузки (30–45 дней) для отлова ретро-изменений статусов, возвратов и корректировок комиссий.

### 1.6. Расширение новыми модулями без переработки ядра

1. **Единые контракты данных:** новые модули читают нормализованные таблицы ядра или выделенные read-only SQL Views / Materialized Views, не дублируя учёт.
2. **Transactional Outbox (доменные события):** при изменении партий, продаж или финотчётов ядро пишет событие (`batch.received`, `sale.recorded`, `fifo.recalculated`, `period.adjusted`) в таблицу outbox; подписчики (алерты, автозакупка, пересчёт витрин, вебхуки) реагируют асинхронно без жёсткой связности.
3. **ИИ-ассистенты и агенты:** подключаются через слой read-only API / MCP-инструментов (с параметризованными запросами к аналитическим View) и не имеют прав прямой записи в финансовые таблицы.

---

## Часть 2. Развитие системы и эксплуатация (Задание №3)

### 2.1. Интеграции

- **Автоматическое получение данных:** планировщик запускает периодические задачи (например, продажи — каждые 15–30 минут, финансовые отчёты и начисления — раз в сутки + финальная сверка недели/месяца) через очереди задач с retry, backoff и Circuit Breaker на недоступность API МП.
- **Повторное получение одних и тех же операций (идемпотентность):** уникальные ключи `UNIQUE(marketplace, external_op_id)` / `UNIQUE(marketplace, external_id)` и `ON CONFLICT DO UPDATE` (при этом для ручных записей используется `NULL`, а не пустая строка). Сырые события дедуплицируются по `(marketplace, external_event_id)`.
- **Изменения за предыдущий период:** регулярное «скользящее окно» перевыгрузки и сравнение `payload_hash`. Если изменился уже закрытый период — исходная проводка не затирается вслепую: создаётся корректирующая/сторнирующая запись с привязкой к дате корректировки (или новая версия отчёта с аудитом), после чего затронутые `product_id` и витрины помечаются на пересчёт.
- **Контроль полноты данных:** ежедневная автоматическая сверка (reconciliation): сумма и количество строк из сырого отчёта МП vs сумма в доменных таблицах vs итоговая сумма к перечислению. Алерты при расхождении > 0 ₽, пропуске дат, росте нераспознанных `external_sku` или зависшем курсоре синхронизации.

### 2.2. Производительность (отчёт начал формироваться 40 секунд)

**Что проверять в первую очередь:**
1. `EXPLAIN (ANALYZE, BUFFERS)` медленного запроса (seq scan, дорогие sort/hash join, неэффективные CTE).
2. `pg_stat_statements` — топ запросов по суммарному и среднему времени, доля lock waits / I/O.
3. N+1 запросы в ORM, размер передаваемого JSON (не тянем ли в UI тысячи сырых строк вместо агрегатов) и отсутствие тайм-аутов/кэша.

**Технические решения (по мере роста нагрузки):**
1. Составные индексы под реальные фильтры: `(sold_at, marketplace, product_id)`, `(product_id, received_at, id)`, `(sale_id)`.
2. Предвычисленные `fifo_allocations`: не пересчитывать FIFO «на лету» при каждом открытии дашборда.
3. Предагрегированные дневные/месячные витрины (`MATERIALIZED VIEW` с `REFRESH CONCURRENTLY` или инкрементальные rollup-таблицы) — отчёт читает десятки/сотни строк вместо миллионов.
4. Redis-кэш для горячих периодов с инвалидацией по событию пересчёта.
5. Партиционирование `raw_marketplace_events` и `expenses` по месяцам; при десятках/сотнях миллионов строк — вынос аналитики в ClickHouse (CQRS: Postgres для OLTP, ClickHouse для OLAP).

### 2.3. Стабильность

- **Тестирование изменений:** пирамида тестов — unit/интеграционные `pytest` на реальном PostgreSQL (включая крайние случаи FIFO, промежуточный дефицит, ретро-поступления, пустые периоды), `vitest` для UI-логики и форматирования денег, Playwright E2E для критических пользовательских сценариев.
- **CI/CD pipeline (наследован от базового шаблона и адаптирован):**
  1. `ruff` + `eslint` (линтинг);
  2. `mypy --strict` + `tsc --noEmit` (типизация);
  3. `pytest` + `vitest`;
  4. Сборка неизменяемых Docker-образов с тегом `sha-<7>` и скан уязвимостей (Trivy);
  5. Playwright E2E smoke на поднятом compose-стеке;
  6. Контролируемый деплой на прод (включается флагом `DEPLOY_ENABLED`), healthcheck и автоматический rollback при падении.
- **Обновление и восстановление:** обратносовместимые миграции по схеме *expand → migrate → contract*, автоматический бэкап PostgreSQL перед миграцией (`pg_dump` / WAL-архивация для PITR), canary/blue-green переключение.
- **Защита от некорректных финпоказателей после релиза:**
  - Автоматические балансовые проверки (инвариант `Закупки == COGS + Остатки`, `Выручка - COGS - Расходы == Прибыль`).
  - Регрессионный прогон на «золотом» эталонном датасете в CI.
  - Теневое сравнение нового расчётного алгоритма со старым на копии прод-БД (diff-отчёт по SKU/дням) перед переключением флага.

### 2.4. Работа с ИИ

- **Инструменты и агенты:** LLM-агент (Devin) в роли coding agent: генерация миграций, доменных сервисов, React-компонентов и тестов поэтапно; человек задавал спецификации этапов и контрольные цифры.
- **Организация работы:** сначала вручную зафиксирована архитектура, границы MVP, схема данных в копейках и контрольные цифры FIFO; задача разбита на этапы с чёткими спецификациями; после генерации каждого этапа — ревью кода, прогон тестов на живом стеке и сверка цифр с эталоном.
- **Самостоятельные решения:** выбор существующего инженерного шаблона (`site-lk`) как базы, отказ от `float` и от мутации остатка в `stock_batches`, введение отдельной таблицы `fifo_allocations` и `raw_marketplace_events`, фиксация инварианта остатков на конец `date_to`, ограничение скоупа MVP, `NullPool` для asyncpg (см. §1.4), хранение seed-датасета константами в `seed.py` вместо файлов `data/`.
- **Найденные и исправленные ошибки:** `AmbiguousParameterError` у asyncpg на `NULL`-параметрах дат → `CAST(:param AS date)`; зависание/`attached to a different loop` при переиспользовании пула между event loop'ами → `NullPool`; двухшаговое подтверждение «Сбросить демо» и strict-mode конфликт двух заголовков «MP Analytics» в E2E.

### 2.5. Самостоятельная постановка задач (что важно добавить сверх ТЗ)

1. **Полноценная обработка возвратов, отмен и брака.**
   На Ozon и WB возвраты генерируют обратную логистику и штрафы, а товар либо возвращается на склад (восстановление партии по исходной себестоимости), либо уходит в брак (списание в убыток). Без этого прибыль и остатки систематически завышаются.
2. **Разделение дат и закрытие финансовых периодов (P&L vs Cash Flow).**
   Дата заказа, дата выкупа, дата финотчёта и дата выплаты на счёт отличаются на недели. Без фиксации закрытых периодов ретро-корректировки маркетплейсов постоянно «переписывают историю» в уже сданных отчётах собственника.
3. **Налоги, ДДС и аллокация косвенных расходов.**
   УСН/НДС, платное хранение, штрафы, самовыкупы, ФОТ и аренда могут полностью съесть «красивую» валовую маржу. Без них бизнес рискует масштабировать фактически убыточные SKU.
4. **Складской учёт в разрезе локаций (Свой склад / FBO Ozon / FBO WB / в пути).**
   Единый «котёл» остатков скрывает out-of-stock на конкретной площадке и замороженные деньги в товарах в пути или неликвиде на FBO.

---

### Приложение. Быстрый чек-лист проверки перед сдачей

- [x] `alembic upgrade head` и `seed.py` проходят на чистой БД.
- [x] `GET /api/dashboard` выдаёт: выручка `6 900 ₽`, FIFO `4 000 ₽`, расходы `1 290 ₽`, прибыль `1 610 ₽`, маржа `23,33%`, остатки `2 800 ₽`.
- [x] Добавление поступления задним числом (`02.12`, Товар А, `1 шт × 500 ₽`) меняет прибыль на `2 110 ₽` и детализацию продажи `05.12`.
- [x] `docs/reporting.sql` исполняется напрямую в PostgreSQL и совпадает с API.
- [x] Проходят `lint`, `typecheck`, `pytest`, `vitest`, `playwright`.