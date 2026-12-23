"""Контрольные цифры демо-датасета и FIFO (золотой эталон).

Требует засеянную БД (в CI: alembic upgrade head && python -m app.seed).
Если БД недоступна — тест помечается skipped.
"""

import asyncio
from datetime import date

import pytest
from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Expense, FifoAllocation, Product, Sale, StockBatch


async def _fetch_figures() -> dict:
    async with SessionLocal() as session:
        purchased = (
            await session.execute(select(func.coalesce(func.sum(StockBatch.quantity * StockBatch.unit_cost_kop), 0)))
        ).scalar_one()
        revenue = (
            await session.execute(
                select(func.coalesce(func.sum(Sale.quantity * Sale.unit_price_kop), 0)).where(Sale.op_type == "sale")
            )
        ).scalar_one()
        cogs = (
            await session.execute(
                select(func.coalesce(func.sum(FifoAllocation.quantity * FifoAllocation.unit_cost_kop), 0))
            )
        ).scalar_one()
        expenses = (await session.execute(select(func.coalesce(func.sum(Expense.amount_kop), 0)))).scalar_one()

        # Остатки на конец последней продажи: по каждой партии минус аллоцированное
        alloc_by_batch = dict(
            (
                await session.execute(
                    select(FifoAllocation.batch_id, func.sum(FifoAllocation.quantity)).group_by(FifoAllocation.batch_id)
                )
            ).all()
        )
        remaining_by_product: dict[str, list[int]] = {}
        batch_rows = (
            await session.execute(
                select(StockBatch.id, StockBatch.product_id, StockBatch.quantity, StockBatch.unit_cost_kop)
            )
        ).all()
        product_skus = dict((await session.execute(select(Product.id, Product.internal_sku))).all())
        for batch_id, product_id, qty, cost in batch_rows:
            left = qty - alloc_by_batch.get(batch_id, 0)
            entry = remaining_by_product.setdefault(product_skus[product_id], [0, 0])
            entry[0] += left
            entry[1] += left * cost

        # COGS по каждой продаже
        cogs_by_sale = dict(
            (
                await session.execute(
                    select(Sale.sold_at, func.sum(FifoAllocation.quantity * FifoAllocation.unit_cost_kop))
                    .join(FifoAllocation, FifoAllocation.sale_id == Sale.id)
                    .group_by(Sale.sold_at)
                )
            ).all()
        )

    return {
        "purchased": purchased,
        "revenue": revenue,
        "cogs": cogs,
        "expenses": expenses,
        "profit": revenue - cogs - expenses,
        "remaining": remaining_by_product,
        "cogs_by_sale": {d.isoformat(): v for d, v in cogs_by_sale.items()},
    }


def test_seed_fifo_control_figures():
    try:
        figures = asyncio.run(_fetch_figures())
    except Exception as exc:  # noqa: BLE001 — любой сбой соединения = нет БД
        pytest.skip(f"PostgreSQL недоступен или не засеян: {exc}")

    assert figures["purchased"] == 680000  # 6 800 ₽, 9 шт
    assert figures["revenue"] == 690000  # 6 900 ₽
    assert figures["cogs"] == 400000  # 4 000 ₽
    assert figures["expenses"] == 129000  # 1 290 ₽
    assert figures["profit"] == 161000  # 1 610 ₽, маржа 23.33%

    # Остатки на 2026-12-07: А — 1 шт / 100 000, Б — 3 шт / 180 000
    assert figures["remaining"]["SKU-A"] == [1, 100000]
    assert figures["remaining"]["SKU-B"] == [3, 180000]

    # FIFO-списание по датам продаж
    assert figures["cogs_by_sale"][date(2026, 12, 5).isoformat()] == 180000  # 1×800 + 1×1000 ₽
    assert figures["cogs_by_sale"][date(2026, 12, 6).isoformat()] == 100000  # 1×1000 ₽
    assert figures["cogs_by_sale"][date(2026, 12, 7).isoformat()] == 120000  # 2×600 ₽
