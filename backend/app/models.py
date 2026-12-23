"""Доменная модель MP Analytics (см. docs/ARCHITECTURE.md).

Деньги — строго BIGINT в копейках. Ручные записи продаж/расходов обязаны
оставлять external_op_id / external_id = NULL (не ""), иначе второй ручной
ввод упадёт на UNIQUE(marketplace, external_*).
"""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import CHAR, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

MARKETPLACES = ("ozon", "wb")
EXPENSE_CATEGORIES = ("commission", "logistics", "ads", "storage", "other")


def _marketplace_check() -> CheckConstraint:
    return CheckConstraint("marketplace IN ('ozon', 'wb')", name="ck_marketplace")


class Base(DeclarativeBase):
    pass


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    internal_sku: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class MarketplaceListing(Base):
    __tablename__ = "marketplace_listings"
    __table_args__ = (
        UniqueConstraint("marketplace", "external_sku", name="uq_listing_marketplace_external_sku"),
        _marketplace_check(),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    product_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("products.id"), nullable=False)
    marketplace: Mapped[str] = mapped_column(String(16), nullable=False)
    external_sku: Mapped[str] = mapped_column(String(128), nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(128), nullable=True)


class RawMarketplaceEvent(Base):
    __tablename__ = "raw_marketplace_events"
    __table_args__ = (
        UniqueConstraint("marketplace", "external_event_id", name="uq_raw_event_marketplace_external_event_id"),
        _marketplace_check(),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    marketplace: Mapped[str] = mapped_column(String(16), nullable=False)
    external_event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    payload_hash: Mapped[str] = mapped_column(CHAR(64), nullable=False)
    payload: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class StockBatch(Base):
    __tablename__ = "stock_batches"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_batch_quantity_positive"),
        CheckConstraint("unit_cost_kop >= 0", name="ck_batch_cost_nonneg"),
        Index("idx_batches_fifo", "product_id", "received_at", "id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    product_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("products.id"), nullable=False)
    received_at: Mapped[date] = mapped_column(Date, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost_kop: Mapped[int] = mapped_column(BigInteger, nullable=False)
    source_doc: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Sale(Base):
    __tablename__ = "sales"
    __table_args__ = (
        UniqueConstraint("marketplace", "external_op_id", name="uq_sale_marketplace_external_op_id"),
        CheckConstraint("marketplace IN ('ozon', 'wb')", name="ck_sale_marketplace"),
        CheckConstraint("op_type IN ('sale', 'return')", name="ck_sale_op_type"),
        CheckConstraint("quantity > 0", name="ck_sale_quantity_positive"),
        CheckConstraint("unit_price_kop >= 0", name="ck_sale_price_nonneg"),
        Index("idx_sales_period", "sold_at", "marketplace", "product_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    product_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("products.id"), nullable=False)
    marketplace: Mapped[str] = mapped_column(String(16), nullable=False)
    op_type: Mapped[str] = mapped_column(String(16), server_default="sale", nullable=False)
    sold_at: Mapped[date] = mapped_column(Date, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_kop: Mapped[int] = mapped_column(BigInteger, nullable=False)
    external_op_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class FifoAllocation(Base):
    __tablename__ = "fifo_allocations"
    __table_args__ = (
        UniqueConstraint("sale_id", "batch_id", name="uq_fifo_sale_batch"),
        CheckConstraint("quantity > 0", name="ck_fifo_quantity_positive"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    sale_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("sales.id", ondelete="CASCADE"), nullable=False)
    batch_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("stock_batches.id"), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost_kop: Mapped[int] = mapped_column(BigInteger, nullable=False)


class Expense(Base):
    __tablename__ = "expenses"
    __table_args__ = (
        UniqueConstraint("marketplace", "external_id", name="uq_expense_marketplace_external_id"),
        CheckConstraint("marketplace IN ('ozon', 'wb')", name="ck_expense_marketplace"),
        CheckConstraint(
            "category IN ('commission', 'logistics', 'ads', 'storage', 'other')",
            name="ck_expense_category",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    sale_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("sales.id", ondelete="CASCADE"), nullable=True)
    marketplace: Mapped[str] = mapped_column(String(16), nullable=False)
    product_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("products.id"), nullable=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    incurred_at: Mapped[date] = mapped_column(Date, nullable=False)
    amount_kop: Mapped[int] = mapped_column(BigInteger, nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
