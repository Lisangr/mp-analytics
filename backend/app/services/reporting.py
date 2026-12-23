"""Сервис отчётности: агрегация данных repositories/reporting.py
(канонический SQL — docs/reporting.sql)."""

from datetime import date
from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Expense, Product, Sale, StockBatch
from app.repositories import reporting as repo
from app.schemas import (
    DashboardOut,
    DateBoundsOut,
    ExpenseLineOut,
    FifoLineOut,
    ListingOut,
    MarketplaceRowOut,
    PeriodOut,
    ProductOut,
    ProductRowOut,
    ReceiptCreate,
    ReceiptOut,
    SaleBreakdownOut,
    SaleCreate,
    SaleLineOut,
    SummaryOut,
)
from app.services.fifo import recalculate_fifo


def margin_pct(revenue_kop: int, profit_kop: int) -> float | None:
    """Маржинальность в %; NULL при нулевой выручке."""
    if revenue_kop == 0:
        return None
    return round(profit_kop / revenue_kop * 100, 2)


def validate_period(date_from: date | None, date_to: date | None) -> None:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from не может быть позже date_to")


def _sum(rows: list[dict[str, Any]], key: str) -> int:
    return sum(int(r[key]) for r in rows)


def _group_sum(rows: list[dict[str, Any]], key: str, value_key: str) -> dict[str, int]:
    result: dict[str, int] = {}
    for row in rows:
        result[row[key]] = result.get(row[key], 0) + int(row[value_key])
    return result


async def list_products(session: AsyncSession) -> list[ProductOut]:
    rows = await repo.fetch_products(session)
    products: dict[int, ProductOut] = {}
    for row in rows:
        product = products.get(row["product_id"])
        if product is None:
            product = ProductOut(
                id=row["product_id"], internal_sku=row["internal_sku"], name=row["product_name"], listings=[]
            )
            products[row["product_id"]] = product
        if row["marketplace"] is not None:
            product.listings.append(
                ListingOut(
                    marketplace=row["marketplace"],
                    external_sku=row["external_sku"],
                    external_id=row["external_id"],
                )
            )
    return list(products.values())


async def get_dashboard(session: AsyncSession, date_from: date | None, date_to: date | None) -> DashboardOut:
    validate_period(date_from, date_to)

    min_date, max_date = await repo.fetch_date_bounds(session)
    lines = await repo.fetch_sales_lines(session, date_from, date_to)
    stock_rows = await repo.fetch_stock(session, date_to)
    category_rows = await repo.fetch_expense_categories(session, date_from, date_to)

    revenue = _sum(lines, "revenue_kop")
    cogs = _sum(lines, "cogs_kop")
    expenses = _sum(lines, "expenses_kop")
    profit = revenue - cogs - expenses

    # Остатки на конец date_to — из стоимостного среза stock_batches
    stock_qty = sum(int(r["remaining_qty"]) for r in stock_rows)
    stock_value = sum(int(r["remaining_value_kop"]) for r in stock_rows)

    expenses_by_category: dict[str, int] = {}
    for row in category_rows:
        expenses_by_category[row["category"]] = expenses_by_category.get(row["category"], 0) + int(row["amount_kop"])

    # Остатки в разрезе товаров
    stock_by_product: dict[int, list[int]] = {}
    stock_names: dict[int, tuple[str, str]] = {}
    for row in stock_rows:
        entry = stock_by_product.setdefault(row["product_id"], [0, 0])
        entry[0] += int(row["remaining_qty"])
        entry[1] += int(row["remaining_value_kop"])
        stock_names[row["product_id"]] = (row["internal_sku"], row["product_name"])

    # Агрегация по товарам и площадкам
    by_product_acc: dict[int, dict[str, Any]] = {}
    for row in lines:
        acc = by_product_acc.setdefault(
            row["product_id"],
            {
                "product_id": row["product_id"],
                "internal_sku": row["internal_sku"],
                "product_name": row["product_name"],
                "revenue_kop": 0,
                "cogs_kop": 0,
                "expenses_kop": 0,
            },
        )
        acc["revenue_kop"] += int(row["revenue_kop"])
        acc["cogs_kop"] += int(row["cogs_kop"])
        acc["expenses_kop"] += int(row["expenses_kop"])

    by_product: list[ProductRowOut] = []
    for acc in by_product_acc.values():
        acc_profit = acc["revenue_kop"] - acc["cogs_kop"] - acc["expenses_kop"]
        stock_qty_p, stock_value_p = stock_by_product.get(acc["product_id"], [0, 0])
        by_product.append(
            ProductRowOut(
                **acc,
                profit_kop=acc_profit,
                margin_pct=margin_pct(acc["revenue_kop"], acc_profit),
                stock_qty=stock_qty_p,
                stock_value_kop=stock_value_p,
            )
        )
    # Товары без продаж в периоде, но с остатком на date_to — тоже в выдаче
    for product_id, (sku, name) in stock_names.items():
        if product_id not in by_product_acc:
            stock_qty_p, stock_value_p = stock_by_product[product_id]
            by_product.append(
                ProductRowOut(
                    product_id=product_id,
                    internal_sku=sku,
                    product_name=name,
                    revenue_kop=0,
                    cogs_kop=0,
                    expenses_kop=0,
                    profit_kop=0,
                    margin_pct=None,
                    stock_qty=stock_qty_p,
                    stock_value_kop=stock_value_p,
                )
            )
    by_product.sort(key=lambda r: r.internal_sku)

    by_marketplace_acc: dict[str, dict[str, Any]] = {}
    for row in lines:
        acc = by_marketplace_acc.setdefault(
            row["marketplace"],
            {"marketplace": row["marketplace"], "revenue_kop": 0, "cogs_kop": 0, "expenses_kop": 0},
        )
        acc["revenue_kop"] += int(row["revenue_kop"])
        acc["cogs_kop"] += int(row["cogs_kop"])
        acc["expenses_kop"] += int(row["expenses_kop"])

    mp_expenses: dict[str, dict[str, int]] = {}
    for row in category_rows:
        mp_expenses.setdefault(row["marketplace"], {})[row["category"]] = int(row["amount_kop"])

    by_marketplace: list[MarketplaceRowOut] = []
    for acc in by_marketplace_acc.values():
        acc_profit = acc["revenue_kop"] - acc["cogs_kop"] - acc["expenses_kop"]
        by_marketplace.append(
            MarketplaceRowOut(
                **acc,
                profit_kop=acc_profit,
                margin_pct=margin_pct(acc["revenue_kop"], acc_profit),
                expenses_by_category=mp_expenses.get(acc["marketplace"], {}),
            )
        )
    by_marketplace.sort(key=lambda r: r.marketplace)

    return DashboardOut(
        period=PeriodOut(date_from=date_from, date_to=date_to),
        date_bounds=DateBoundsOut(min_date=min_date, max_date=max_date),
        summary=SummaryOut(
            revenue_kop=revenue,
            cogs_kop=cogs,
            expenses_kop=expenses,
            profit_kop=profit,
            margin_pct=margin_pct(revenue, profit),
            stock_value_kop=stock_value,
            stock_qty=stock_qty,
        ),
        expenses_by_category=expenses_by_category,
        by_product=by_product,
        by_marketplace=by_marketplace,
    )


async def list_receipts(session: AsyncSession, date_to: date | None) -> list[ReceiptOut]:
    rows = await repo.fetch_stock(session, date_to)
    return [ReceiptOut(**row) for row in rows]


async def list_sales(session: AsyncSession, date_from: date | None, date_to: date | None) -> list[SaleLineOut]:
    validate_period(date_from, date_to)
    return [SaleLineOut(**row) for row in await repo.fetch_sales_lines(session, date_from, date_to)]


async def get_sale_breakdown(session: AsyncSession, sale_id: int) -> SaleBreakdownOut:
    sale = await repo.fetch_sale(session, sale_id)
    if sale is None:
        raise HTTPException(status_code=404, detail="Продажа не найдена")

    product = await session.get(Product, sale.product_id)
    detail = await repo.fetch_sale_breakdown(session, sale_id)

    revenue = sale.quantity * sale.unit_price_kop
    cogs = sum(int(r["quantity"]) * int(r["unit_cost_kop"]) for r in detail["fifo"])
    expenses_kop = sum(int(r["amount_kop"]) for r in detail["expenses"])
    profit = revenue - cogs - expenses_kop

    fifo = [
        FifoLineOut(
            batch_id=r["batch_id"],
            received_at=r["received_at"],
            quantity=r["quantity"],
            unit_cost_kop=r["unit_cost_kop"],
            line_kop=r["quantity"] * r["unit_cost_kop"],
        )
        for r in detail["fifo"]
    ]
    expenses = [ExpenseLineOut(category=r["category"], amount_kop=r["amount_kop"]) for r in detail["expenses"]]

    line = SaleLineOut(
        sale_id=sale.id,
        product_id=sale.product_id,
        internal_sku=product.internal_sku if product else "",
        product_name=product.name if product else "",
        marketplace=sale.marketplace,
        op_type=sale.op_type,
        sold_at=sale.sold_at,
        quantity=sale.quantity,
        unit_price_kop=sale.unit_price_kop,
        revenue_kop=revenue,
        cogs_kop=cogs,
        expenses_kop=expenses_kop,
        profit_kop=profit,
    )
    return SaleBreakdownOut(
        sale=line,
        fifo=fifo,
        expenses=expenses,
        expenses_kop=expenses_kop,
        cogs_kop=cogs,
        profit_kop=profit,
        margin_pct=margin_pct(revenue, profit),
    )


async def create_receipt(session: AsyncSession, body: ReceiptCreate) -> ReceiptOut:
    product = await repo.get_product(session, body.product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")

    batch = StockBatch(
        product_id=body.product_id,
        received_at=body.received_at,
        quantity=body.quantity,
        unit_cost_kop=body.unit_cost_kop,
        source_doc=body.source_doc,
    )
    session.add(batch)
    await session.flush()

    await recalculate_fifo(session, body.product_id)
    await session.commit()

    rows = await repo.fetch_stock(session, None)
    row = next(r for r in rows if r["batch_id"] == batch.id)
    return ReceiptOut(**row)


async def create_sale(session: AsyncSession, body: SaleCreate) -> SaleBreakdownOut:
    product = await repo.get_product(session, body.product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")

    sale = Sale(
        product_id=body.product_id,
        marketplace=body.marketplace,
        sold_at=body.sold_at,
        quantity=body.quantity,
        unit_price_kop=body.unit_price_kop,
        external_op_id=None,
    )
    session.add(sale)
    await session.flush()

    for category, amount in (
        ("commission", body.commission_kop),
        ("logistics", body.logistics_kop),
        ("ads", body.ads_kop),
    ):
        if amount > 0:
            session.add(
                Expense(
                    sale_id=sale.id,
                    marketplace=body.marketplace,
                    product_id=body.product_id,
                    category=category,
                    incurred_at=body.sold_at,
                    amount_kop=amount,
                    external_id=None,
                )
            )

    await recalculate_fifo(session, body.product_id)
    await session.commit()

    return await get_sale_breakdown(session, sale.id)
