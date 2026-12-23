"""domain schema: products, marketplace_listings, raw_marketplace_events,
stock_batches, sales, fifo_allocations, expenses

Revision ID: 0002_domain_schema
Revises: 0001_initial
Create Date: 2026-12-23
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_domain_schema"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "products",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("internal_sku", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("internal_sku", name="products_internal_sku_key"),
    )
    op.create_table(
        "marketplace_listings",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("product_id", sa.BigInteger(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("marketplace", sa.String(length=16), nullable=False),
        sa.Column("external_sku", sa.String(length=128), nullable=False),
        sa.Column("external_id", sa.String(length=128), nullable=True),
        sa.UniqueConstraint("marketplace", "external_sku", name="uq_listing_marketplace_external_sku"),
        sa.CheckConstraint("marketplace IN ('ozon', 'wb')", name="ck_marketplace"),
    )
    op.create_table(
        "raw_marketplace_events",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("marketplace", sa.String(length=16), nullable=False),
        sa.Column("external_event_id", sa.String(length=128), nullable=False),
        sa.Column("payload_hash", postgresql.CHAR(length=64), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("marketplace", "external_event_id", name="uq_raw_event_marketplace_external_event_id"),
        sa.CheckConstraint("marketplace IN ('ozon', 'wb')", name="ck_marketplace"),
    )
    op.create_table(
        "stock_batches",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("product_id", sa.BigInteger(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("received_at", sa.Date(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_cost_kop", sa.BigInteger(), nullable=False),
        sa.Column("source_doc", sa.String(length=128), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("quantity > 0", name="ck_batch_quantity_positive"),
        sa.CheckConstraint("unit_cost_kop >= 0", name="ck_batch_cost_nonneg"),
    )
    op.create_index("idx_batches_fifo", "stock_batches", ["product_id", "received_at", "id"])
    op.create_table(
        "sales",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("product_id", sa.BigInteger(), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("marketplace", sa.String(length=16), nullable=False),
        sa.Column("op_type", sa.String(length=16), server_default="sale", nullable=False),
        sa.Column("sold_at", sa.Date(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price_kop", sa.BigInteger(), nullable=False),
        sa.Column("external_op_id", sa.String(length=128), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("marketplace", "external_op_id", name="uq_sale_marketplace_external_op_id"),
        sa.CheckConstraint("marketplace IN ('ozon', 'wb')", name="ck_sale_marketplace"),
        sa.CheckConstraint("op_type IN ('sale', 'return')", name="ck_sale_op_type"),
        sa.CheckConstraint("quantity > 0", name="ck_sale_quantity_positive"),
        sa.CheckConstraint("unit_price_kop >= 0", name="ck_sale_price_nonneg"),
    )
    op.create_index("idx_sales_period", "sales", ["sold_at", "marketplace", "product_id"])
    op.create_table(
        "fifo_allocations",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("sale_id", sa.BigInteger(), sa.ForeignKey("sales.id", ondelete="CASCADE"), nullable=False),
        sa.Column("batch_id", sa.BigInteger(), sa.ForeignKey("stock_batches.id"), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_cost_kop", sa.BigInteger(), nullable=False),
        sa.UniqueConstraint("sale_id", "batch_id", name="uq_fifo_sale_batch"),
        sa.CheckConstraint("quantity > 0", name="ck_fifo_quantity_positive"),
    )
    op.create_table(
        "expenses",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("sale_id", sa.BigInteger(), sa.ForeignKey("sales.id", ondelete="CASCADE"), nullable=True),
        sa.Column("marketplace", sa.String(length=16), nullable=False),
        sa.Column("product_id", sa.BigInteger(), sa.ForeignKey("products.id"), nullable=True),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("incurred_at", sa.Date(), nullable=False),
        sa.Column("amount_kop", sa.BigInteger(), nullable=False),
        sa.Column("external_id", sa.String(length=128), nullable=True),
        sa.UniqueConstraint("marketplace", "external_id", name="uq_expense_marketplace_external_id"),
        sa.CheckConstraint("marketplace IN ('ozon', 'wb')", name="ck_expense_marketplace"),
        sa.CheckConstraint(
            "category IN ('commission', 'logistics', 'ads', 'storage', 'other')",
            name="ck_expense_category",
        ),
    )


def downgrade() -> None:
    op.drop_table("expenses")
    op.drop_table("fifo_allocations")
    op.drop_index("idx_sales_period", table_name="sales")
    op.drop_table("sales")
    op.drop_index("idx_batches_fifo", table_name="stock_batches")
    op.drop_table("stock_batches")
    op.drop_table("raw_marketplace_events")
    op.drop_table("marketplace_listings")
    op.drop_table("products")
