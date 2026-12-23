"""Идемпотентный сидинг демо-данных MP Analytics (год 2026).

CLI: ``python -m app.seed [--force]``
Без --force сеет только пустую БД (безопасно для prod-деплоев).

Эталонные контрольные значения (см. docs/ARCHITECTURE.md, чек-лист):
- закуплено 680000 (9 шт), выручка 690000, FIFO COGS 400000,
  расходы 129000, прибыль 161000 (маржа 23.33%);
- остатки на 2026-12-07: А — 1 шт / 100000, Б — 3 шт / 180000.
"""

import argparse
import asyncio
import hashlib
import json
from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import SessionLocal
from app.models import (
    Expense,
    FifoAllocation,
    MarketplaceListing,
    Product,
    RawMarketplaceEvent,
    Sale,
    StockBatch,
)
from app.services.fifo import recalculate_fifo

# --- Демо-набор: 2 товара × 2 площадки, 3 партии, 3 продажи с расходами ---

_PRODUCTS = [("SKU-A", "Товар А"), ("SKU-B", "Товар Б")]

_LISTINGS = [
    ("SKU-A", "ozon", "A-OFFER-001", "50001"),
    ("SKU-A", "wb", "A-NM-001", "chrt-1001"),
    ("SKU-B", "ozon", "B-OFFER-001", "50002"),
    ("SKU-B", "wb", "B-NM-001", "chrt-1002"),
]

_BATCHES = [
    ("SKU-A", date(2026, 12, 1), 1, 80000, "ПП-2026-001"),
    ("SKU-A", date(2026, 12, 3), 3, 100000, "ПП-2026-002"),
    ("SKU-B", date(2026, 12, 4), 5, 60000, "ПП-2026-003"),
]

# (sku, marketplace, sold_at, qty, price_kop, external_op_id)
_SALES = [
    ("SKU-A", "ozon", date(2026, 12, 5), 2, 150000, "OZ-2026-0001"),
    ("SKU-A", "wb", date(2026, 12, 6), 1, 150000, "WB-2026-0001"),
    ("SKU-B", "ozon", date(2026, 12, 7), 2, 120000, "OZ-2026-0002"),
]

# (category, amount_kop) на каждую продажу, incurred_at = sold_at, sale_id проставляется
_EXPENSES = [
    ("commission", 30000),
    ("logistics", 10000),
    ("ads", 15000),
]

_WB_EXPENSES = [
    ("commission", 15000),
    ("logistics", 5000),
    ("ads", 10000),
]

_B_EXPENSES = [
    ("commission", 24000),
    ("logistics", 12000),
    ("ads", 8000),
]

_SALE_EXPENSES = [_EXPENSES, _WB_EXPENSES, _B_EXPENSES]


def _event_payload(
    marketplace: str, external_op_id: str, sold_at: date, quantity: int, price_kop: int
) -> dict[str, object]:
    return {
        "event": "sale",
        "marketplace": marketplace,
        "external_op_id": external_op_id,
        "sold_at": sold_at.isoformat(),
        "quantity": quantity,
        "unit_price_kop": price_kop,
    }


def _payload_hash(payload: dict[str, object]) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def seed_database(session: AsyncSession, force: bool = False) -> bool:
    """Загружает демо-данные MP Analytics. Возвращает True, если данные записаны."""
    count = (await session.execute(select(func.count()).select_from(Product))).scalar_one()
    if count and not force:
        return False

    for model in (FifoAllocation, Expense, Sale, StockBatch, MarketplaceListing, RawMarketplaceEvent, Product):
        await session.execute(delete(model))

    products = {sku: Product(internal_sku=sku, name=name) for sku, name in _PRODUCTS}
    session.add_all(products.values())
    await session.flush()

    for sku, marketplace, external_sku, external_id in _LISTINGS:
        session.add(
            MarketplaceListing(
                product_id=products[sku].id,
                marketplace=marketplace,
                external_sku=external_sku,
                external_id=external_id,
            )
        )

    for sku, received_at, quantity, unit_cost_kop, source_doc in _BATCHES:
        session.add(
            StockBatch(
                product_id=products[sku].id,
                received_at=received_at,
                quantity=quantity,
                unit_cost_kop=unit_cost_kop,
                source_doc=source_doc,
            )
        )

    for idx, (sku, marketplace, sold_at, quantity, price_kop, external_op_id) in enumerate(_SALES):
        sale = Sale(
            product_id=products[sku].id,
            marketplace=marketplace,
            sold_at=sold_at,
            quantity=quantity,
            unit_price_kop=price_kop,
            external_op_id=external_op_id,
        )
        session.add(sale)
        await session.flush()

        for category, amount_kop in _SALE_EXPENSES[idx]:
            session.add(
                Expense(
                    sale_id=sale.id,
                    marketplace=marketplace,
                    product_id=products[sku].id,
                    category=category,
                    incurred_at=sold_at,
                    amount_kop=amount_kop,
                )
            )

        payload = _event_payload(marketplace, external_op_id, sold_at, quantity, price_kop)
        session.add(
            RawMarketplaceEvent(
                marketplace=marketplace,
                external_event_id=f"{external_op_id}-evt",
                payload_hash=_payload_hash(payload),
                payload=payload,
            )
        )

    await session.flush()
    for product in products.values():
        await recalculate_fifo(session, product.id)

    await session.commit()
    return True


async def _run(force: bool) -> None:
    async with SessionLocal() as session:
        seeded = await seed_database(session, force=force)
    if seeded:
        print("Демо-данные загружены (2026, Товары А/Б)")
    else:
        print("БД уже содержит данные — пропуск (для перезаписи используйте --force)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Сидинг демо-данных MP Analytics")
    parser.add_argument("--force", action="store_true", help="перезаписать существующие данные")
    args = parser.parse_args()
    asyncio.run(_run(args.force))


if __name__ == "__main__":
    main()
