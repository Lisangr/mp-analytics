from datetime import date

from fastapi import APIRouter, Depends, Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.schemas import (
    DashboardOut,
    ProductOut,
    ReceiptCreate,
    ReceiptOut,
    SaleBreakdownOut,
    SaleCreate,
    SaleLineOut,
)
from app.seed import seed_database
from app.services import reporting as service

router = APIRouter(prefix="/api")

limiter = Limiter(key_func=get_remote_address, enabled=settings.rate_limit_enabled)


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/products", response_model=list[ProductOut])
async def list_products(db: AsyncSession = Depends(get_db)) -> list[ProductOut]:
    return await service.list_products(db)


@router.get("/dashboard", response_model=DashboardOut)
async def get_dashboard(
    date_from: date | None = None,
    date_to: date | None = None,
    db: AsyncSession = Depends(get_db),
) -> DashboardOut:
    return await service.get_dashboard(db, date_from, date_to)


@router.get("/receipts", response_model=list[ReceiptOut])
async def list_receipts(
    date_to: date | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[ReceiptOut]:
    return await service.list_receipts(db, date_to)


@router.post("/receipts", response_model=ReceiptOut, status_code=201)
async def create_receipt(body: ReceiptCreate, db: AsyncSession = Depends(get_db)) -> ReceiptOut:
    return await service.create_receipt(db, body)


@router.get("/sales", response_model=list[SaleLineOut])
async def list_sales(
    date_from: date | None = None,
    date_to: date | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[SaleLineOut]:
    return await service.list_sales(db, date_from, date_to)


@router.post("/sales", response_model=SaleBreakdownOut, status_code=201)
async def create_sale(body: SaleCreate, db: AsyncSession = Depends(get_db)) -> SaleBreakdownOut:
    return await service.create_sale(db, body)


@router.get("/sales/{sale_id}/breakdown", response_model=SaleBreakdownOut)
async def get_sale_breakdown(sale_id: int, db: AsyncSession = Depends(get_db)) -> SaleBreakdownOut:
    return await service.get_sale_breakdown(db, sale_id)


@router.post("/demo/reset")
@limiter.limit("5/minute")
async def reset_demo(request: Request, db: AsyncSession = Depends(get_db)) -> dict[str, bool]:
    await seed_database(db, force=True)
    return {"ok": True}
