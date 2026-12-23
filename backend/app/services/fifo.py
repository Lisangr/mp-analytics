"""FIFO-движок: детерминированный пересчёт fifo_allocations.

Правила (docs/ARCHITECTURE.md §1.3):
- работает в текущей транзакции, блокирует stock_batches и sales продукта
  через SELECT ... FOR UPDATE;
- продажи и партии обрабатываются в детерминированном порядке
  (sold_at, id) / (received_at, id);
- продажа потребляет только партии с received_at <= sold_at — это ловит
  дефицит на любую промежуточную дату, включая ретро-поступления;
- op_type='return' не поддерживается в MVP — NotImplementedError;
- нехватка остатка — InsufficientStockError (в API маппится в HTTP 422,
  транзакция откатывается).
"""

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import FifoAllocation, Sale, StockBatch


class InsufficientStockError(Exception):
    """Недостаточно остатка для FIFO-списания по состоянию на sold_at."""


async def recalculate_fifo(session: AsyncSession, product_id: int) -> None:
    batches = list(
        (
            await session.execute(
                select(StockBatch)
                .where(StockBatch.product_id == product_id)
                .order_by(StockBatch.received_at, StockBatch.id)
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    sales = list(
        (
            await session.execute(
                select(Sale).where(Sale.product_id == product_id).order_by(Sale.sold_at, Sale.id).with_for_update()
            )
        )
        .scalars()
        .all()
    )

    await session.execute(
        delete(FifoAllocation).where(FifoAllocation.sale_id.in_(select(Sale.id).where(Sale.product_id == product_id)))
    )

    remaining = {batch.id: batch.quantity for batch in batches}
    for sale in sales:
        if sale.op_type == "return":
            raise NotImplementedError("Возвраты не поддерживаются в MVP FIFO")
        need = sale.quantity
        for batch in batches:
            if need == 0:
                break
            if batch.received_at > sale.sold_at:
                break
            available = remaining[batch.id]
            if available <= 0:
                continue
            take = min(available, need)
            session.add(
                FifoAllocation(
                    sale_id=sale.id,
                    batch_id=batch.id,
                    quantity=take,
                    unit_cost_kop=batch.unit_cost_kop,
                )
            )
            remaining[batch.id] -= take
            need -= take
        if need > 0:
            raise InsufficientStockError(
                f"Недостаточно остатка для продажи #{sale.id} "
                f"(product_id={product_id}, не хватает {need} шт. на {sale.sold_at})"
            )

    await session.flush()
