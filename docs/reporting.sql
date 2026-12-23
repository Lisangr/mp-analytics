-- MP Analytics: канонические аналитические запросы.
--
-- Тот же SQL (через sqlalchemy.text) используется сервисом отчётности
-- в backend/app/repositories/reporting.py — при изменении синхронизировать.
--
-- Общие правила:
--  *sale_cogs* и *sale_expenses* — предварительные CTE с GROUP BY sale_id:
--  защита от fan-out и двойного подсчёта при JOIN.
--  Период фильтруется строго через (:date_from IS NULL OR ...) —
--  НЕ BETWEEN, чтобы NULL-границы работали как открытые.
--  Остатки считаются на конец :date_to (NULL = по всем данным):
--  партии с received_at <= :date_to минус FIFO-списания по продажам
--  с sold_at <= :date_to.

-- ---------------------------------------------------------------------------
-- 1. Построчная аналитика продаж (grain = одна продажа).
-- ---------------------------------------------------------------------------
WITH sale_cogs AS (
    SELECT f.sale_id,
           SUM(f.quantity * f.unit_cost_kop) AS cogs_kop
    FROM fifo_allocations f
    GROUP BY f.sale_id
),
sale_expenses AS (
    SELECT e.sale_id,
           SUM(e.amount_kop) AS expenses_kop
    FROM expenses e
    JOIN sales s ON s.id = e.sale_id
    WHERE (CAST(:date_from AS date) IS NULL OR s.sold_at >= CAST(:date_from AS date))
      AND (CAST(:date_to AS date)   IS NULL OR s.sold_at <= CAST(:date_to AS date))
    GROUP BY e.sale_id
),
sale_lines AS (
    SELECT s.id                       AS sale_id,
           s.product_id,
           p.internal_sku,
           p.name                     AS product_name,
           s.marketplace,
           s.op_type,
           s.sold_at,
           s.quantity,
           s.unit_price_kop,
           s.quantity * s.unit_price_kop AS revenue_kop,
           COALESCE(sc.cogs_kop, 0)       AS cogs_kop,
           COALESCE(se.expenses_kop, 0)   AS expenses_kop
    FROM sales s
    JOIN products p ON p.id = s.product_id
    LEFT JOIN sale_cogs     sc ON sc.sale_id = s.id
    LEFT JOIN sale_expenses se ON se.sale_id = s.id
    WHERE (CAST(:date_from AS date) IS NULL OR s.sold_at >= CAST(:date_from AS date))
      AND (CAST(:date_to AS date)   IS NULL OR s.sold_at <= CAST(:date_to AS date))
)
SELECT sale_id,
       product_id,
       internal_sku,
       product_name,
       marketplace,
       op_type,
       sold_at,
       quantity,
       unit_price_kop,
       revenue_kop,
       cogs_kop,
       expenses_kop,
       revenue_kop - cogs_kop - expenses_kop AS profit_kop
FROM sale_lines
ORDER BY sold_at, sale_id;

-- ---------------------------------------------------------------------------
-- 2. Остатки и партии на конец :date_to (также используется /api/receipts).
-- ---------------------------------------------------------------------------
WITH batch_alloc AS (
    SELECT f.batch_id,
           SUM(f.quantity) AS allocated_qty
    FROM fifo_allocations f
    JOIN sales s ON s.id = f.sale_id
    WHERE (CAST(:date_to AS date) IS NULL OR s.sold_at <= CAST(:date_to AS date))
    GROUP BY f.batch_id
)
SELECT b.id                                    AS batch_id,
       b.product_id,
       p.internal_sku,
       p.name                                  AS product_name,
       b.received_at,
       b.quantity,
       COALESCE(ba.allocated_qty, 0)            AS allocated_qty,
       b.quantity - COALESCE(ba.allocated_qty, 0) AS remaining_qty,
       b.unit_cost_kop,
       (b.quantity - COALESCE(ba.allocated_qty, 0)) * b.unit_cost_kop
                                                AS remaining_value_kop
FROM stock_batches b
JOIN products p ON p.id = b.product_id
LEFT JOIN batch_alloc ba ON ba.batch_id = b.id
WHERE (CAST(:date_to AS date) IS NULL OR b.received_at <= CAST(:date_to AS date))
ORDER BY p.internal_sku, b.received_at, b.id;

-- ---------------------------------------------------------------------------
-- 3. Расходы по статьям и площадкам за период (привязка через продажу).
-- ---------------------------------------------------------------------------
SELECT s.marketplace,
       e.category,
       SUM(e.amount_kop) AS amount_kop
FROM expenses e
JOIN sales s ON s.id = e.sale_id
WHERE (CAST(:date_from AS date) IS NULL OR s.sold_at >= CAST(:date_from AS date))
  AND (CAST(:date_to AS date)   IS NULL OR s.sold_at <= CAST(:date_to AS date))
GROUP BY s.marketplace, e.category
ORDER BY s.marketplace, e.category;
