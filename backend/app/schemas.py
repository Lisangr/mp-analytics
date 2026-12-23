from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ListingOut(BaseModel):
    marketplace: str
    external_sku: str
    external_id: str | None = None


class ProductOut(BaseModel):
    id: int
    internal_sku: str
    name: str
    listings: list[ListingOut]


class PeriodOut(BaseModel):
    date_from: date | None = None
    date_to: date | None = None


class DateBoundsOut(BaseModel):
    min_date: date | None = None
    max_date: date | None = None


class SummaryOut(BaseModel):
    revenue_kop: int
    cogs_kop: int
    expenses_kop: int
    profit_kop: int
    margin_pct: float | None
    stock_value_kop: int
    stock_qty: int


class ProductRowOut(BaseModel):
    product_id: int
    internal_sku: str
    product_name: str
    revenue_kop: int
    cogs_kop: int
    expenses_kop: int
    profit_kop: int
    margin_pct: float | None
    stock_qty: int
    stock_value_kop: int


class MarketplaceRowOut(BaseModel):
    marketplace: str
    revenue_kop: int
    cogs_kop: int
    expenses_kop: int
    profit_kop: int
    margin_pct: float | None
    expenses_by_category: dict[str, int]


class DashboardOut(BaseModel):
    period: PeriodOut
    date_bounds: DateBoundsOut
    summary: SummaryOut
    expenses_by_category: dict[str, int]
    by_product: list[ProductRowOut]
    by_marketplace: list[MarketplaceRowOut]


class ReceiptOut(BaseModel):
    batch_id: int
    product_id: int
    internal_sku: str
    product_name: str
    received_at: date
    quantity: int
    allocated_qty: int
    remaining_qty: int
    unit_cost_kop: int
    remaining_value_kop: int


class ReceiptCreate(BaseModel):
    product_id: int
    received_at: date
    quantity: int = Field(gt=0)
    unit_cost_kop: int = Field(ge=0)
    source_doc: str | None = Field(default=None, max_length=128)


class SaleLineOut(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sale_id: int
    product_id: int
    internal_sku: str
    product_name: str
    marketplace: str
    op_type: str
    sold_at: date
    quantity: int
    unit_price_kop: int
    revenue_kop: int
    cogs_kop: int
    expenses_kop: int
    profit_kop: int


class SaleCreate(BaseModel):
    product_id: int
    marketplace: Literal["ozon", "wb"]
    sold_at: date
    quantity: int = Field(gt=0)
    unit_price_kop: int = Field(ge=0)
    commission_kop: int = Field(default=0, ge=0)
    logistics_kop: int = Field(default=0, ge=0)
    ads_kop: int = Field(default=0, ge=0)


class FifoLineOut(BaseModel):
    batch_id: int
    received_at: date
    quantity: int
    unit_cost_kop: int
    line_kop: int


class ExpenseLineOut(BaseModel):
    category: str
    amount_kop: int


class SaleBreakdownOut(BaseModel):
    sale: SaleLineOut
    fifo: list[FifoLineOut]
    expenses: list[ExpenseLineOut]
    expenses_kop: int
    cogs_kop: int
    profit_kop: int
    margin_pct: float | None
