"""Запросы отчётности. SQL идентичен docs/reporting.sql — при изменении
синхронизировать оба места."""

from datetime import date
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import FifoAllocation, Product, Sale, StockBatch

# --- docs/reporting.sql §1: построчная аналитика продаж ---
SALES_LINES_SQL = """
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
"""

# --- docs/reporting.sql §2: остатки и партии на конец :date_to ---
STOCK_SQL = """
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
"""

# --- docs/reporting.sql §3: расходы по статьям и площадкам ---
EXPENSE_CATEGORIES_SQL = """
SELECT s.marketplace,
       e.category,
       SUM(e.amount_kop) AS amount_kop
FROM expenses e
JOIN sales s ON s.id = e.sale_id
WHERE (CAST(:date_from AS date) IS NULL OR s.sold_at >= CAST(:date_from AS date))
  AND (CAST(:date_to AS date)   IS NULL OR s.sold_at <= CAST(:date_to AS date))
GROUP BY s.marketplace, e.category
ORDER BY s.marketplace, e.category;
"""

DATE_BOUNDS_SQL = "SELECT MIN(sold_at) AS min_date, MAX(sold_at) AS max_date FROM sales"

PRODUCTS_SQL = """
SELECT p.id AS product_id,
       p.internal_sku,
       p.name AS product_name,
       l.marketplace,
       l.external_sku,
       l.external_id
FROM products p
LEFT JOIN marketplace_listings l ON l.product_id = p.id
ORDER BY p.internal_sku, l.marketplace;
"""


def _params(date_from: date | None, date_to: date | None) -> dict[str, date | None]:
    return {"date_from": date_from, "date_to": date_to}


async def fetch_sales_lines(
    session: AsyncSession, date_from: date | None, date_to: date | None
) -> list[dict[str, Any]]:
    result = await session.execute(text(SALES_LINES_SQL), _params(date_from, date_to))
    return [dict(row._mapping) for row in result]


async def fetch_stock(session: AsyncSession, date_to: date | None) -> list[dict[str, Any]]:
    result = await session.execute(text(STOCK_SQL), {"date_to": date_to})
    return [dict(row._mapping) for row in result]


async def fetch_expense_categories(
    session: AsyncSession, date_from: date | None, date_to: date | None
) -> list[dict[str, Any]]:
    result = await session.execute(text(EXPENSE_CATEGORIES_SQL), _params(date_from, date_to))
    return [dict(row._mapping) for row in result]


async def fetch_date_bounds(session: AsyncSession) -> tuple[date | None, date | None]:
    result = await session.execute(text(DATE_BOUNDS_SQL))
    row = result.one()
    return row.min_date, row.max_date


async def fetch_products(session: AsyncSession) -> list[dict[str, Any]]:
    result = await session.execute(text(PRODUCTS_SQL))
    return [dict(row._mapping) for row in result]


async def get_product(session: AsyncSession, product_id: int) -> Product | None:
    return await session.get(Product, product_id)


async def fetch_sale(session: AsyncSession, sale_id: int) -> Sale | None:
    return await session.get(Sale, sale_id)


async def fetch_sale_breakdown(session: AsyncSession, sale_id: int) -> dict[str, list[dict[str, Any]]]:
    """Детализация продажи: позиции FIFO и расходы по статьям."""
    fifo_rows = (
        (
            await session.execute(
                select(
                    FifoAllocation.batch_id,
                    StockBatch.received_at,
                    FifoAllocation.quantity,
                    FifoAllocation.unit_cost_kop,
                )
                .join(StockBatch, StockBatch.id == FifoAllocation.batch_id)
                .where(FifoAllocation.sale_id == sale_id)
                .order_by(StockBatch.received_at, StockBatch.id)
            )
        )
        .mappings()
        .all()
    )
    expense_rows = (
        (
            await session.execute(
                text(
                    """
                    SELECT category, SUM(amount_kop) AS amount_kop
                    FROM expenses
                    WHERE sale_id = :sale_id
                    GROUP BY category
                    ORDER BY category
                    """
                ),
                {"sale_id": sale_id},
            )
        )
        .mappings()
        .all()
    )
    return {
        "fifo": [dict(r) for r in fifo_rows],
        "expenses": [dict(r) for r in expense_rows],
    }
