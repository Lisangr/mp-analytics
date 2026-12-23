"""Интеграционные тесты API отчётности на засеянной БД (золотой эталон).

Перед каждым тестом демо-данные сбрасываются через POST /api/demo/reset
(rate-limit лимитера сбрасывается вручную — в CI RATE_LIMIT_ENABLED=true).
Если БД недоступна — тесты помечаются skipped.
"""

import pytest
from fastapi.testclient import TestClient

from app.api.routes import limiter
from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def fresh_db(client):
    limiter.reset()
    try:
        resp = client.post("/api/demo/reset")
    except Exception as exc:  # noqa: BLE001 — любой сбой соединения = нет БД
        pytest.skip(f"PostgreSQL недоступен: {exc}")
    assert resp.status_code == 200


def _dashboard(client, **params) -> dict:
    resp = client.get("/api/dashboard", params=params or None)
    assert resp.status_code == 200
    return resp.json()


def _sales(client, **params) -> list[dict]:
    resp = client.get("/api/sales", params=params or None)
    assert resp.status_code == 200
    return resp.json()


def _product_id(client, sku: str) -> int:
    products = client.get("/api/products").json()
    return next(p["id"] for p in products if p["internal_sku"] == sku)


def _sale_id(client, sold_at: str) -> int:
    return next(s["sale_id"] for s in _sales(client) if s["sold_at"] == sold_at)


def test_seed_kpis_and_balance_invariant(client):
    data = _dashboard(client)
    summary = data["summary"]

    # Эталонные KPI
    assert summary["revenue_kop"] == 690000
    assert summary["cogs_kop"] == 400000
    assert summary["expenses_kop"] == 129000
    assert summary["profit_kop"] == 161000
    assert summary["margin_pct"] == 23.33
    assert summary["stock_value_kop"] == 280000
    assert summary["stock_qty"] == 4

    # Балансовый инвариант: закуплено == COGS + остатки (в копейках)
    receipts = client.get("/api/receipts").json()
    purchased = sum(r["quantity"] * r["unit_cost_kop"] for r in receipts)
    assert purchased == 680000
    assert purchased == summary["cogs_kop"] + summary["stock_value_kop"]

    # Разбивка по товарам
    by_sku = {p["internal_sku"]: p for p in data["by_product"]}
    assert by_sku["SKU-A"]["profit_kop"] == 85000
    assert by_sku["SKU-A"]["margin_pct"] == 18.89
    assert by_sku["SKU-A"]["stock_qty"] == 1
    assert by_sku["SKU-A"]["stock_value_kop"] == 100000
    assert by_sku["SKU-B"]["profit_kop"] == 76000
    assert by_sku["SKU-B"]["margin_pct"] == 31.67
    assert by_sku["SKU-B"]["stock_qty"] == 3
    assert by_sku["SKU-B"]["stock_value_kop"] == 180000

    # Разбивка по маркетплейсам
    by_mp = {m["marketplace"]: m for m in data["by_marketplace"]}
    assert by_mp["ozon"]["profit_kop"] == 141000
    assert by_mp["ozon"]["margin_pct"] == 26.11
    assert by_mp["wb"]["profit_kop"] == 20000
    assert by_mp["wb"]["margin_pct"] == 13.33


def test_fifo_breakdown_exact(client):
    # Продажа 05.12: 1×800 ₽ (партия 01.12) + 1×1000 ₽ (партия 03.12)
    resp = client.get(f"/api/sales/{_sale_id(client, '2026-12-05')}/breakdown")
    assert resp.status_code == 200
    data = resp.json()
    assert data["cogs_kop"] == 180000
    assert [(f["unit_cost_kop"], f["quantity"]) for f in data["fifo"]] == [
        (80000, 1),
        (100000, 1),
    ]

    # Продажа 06.12: 1×1000 ₽ — только из партии 03.12
    resp = client.get(f"/api/sales/{_sale_id(client, '2026-12-06')}/breakdown")
    assert resp.status_code == 200
    data = resp.json()
    assert data["cogs_kop"] == 100000
    assert [(f["unit_cost_kop"], f["quantity"]) for f in data["fifo"]] == [(100000, 1)]


def test_backdated_receipt_recalculates_fifo(client):
    product_a = _product_id(client, "SKU-A")

    # Партия Товара А задним числом: 02.12, 1 шт × 500 ₽
    resp = client.post(
        "/api/receipts",
        json={
            "product_id": product_a,
            "received_at": "2026-12-02",
            "quantity": 1,
            "unit_cost_kop": 50000,
            "source_doc": "TEST-BACKDATE",
        },
    )
    assert resp.status_code == 201, resp.text

    # 05.12: COGS 130 000 (1×800 + 1×500 ₽), прибыль 115 000
    sale_05 = client.get(f"/api/sales/{_sale_id(client, '2026-12-05')}/breakdown").json()
    assert sale_05["cogs_kop"] == 130000
    assert sale_05["profit_kop"] == 115000

    # 06.12: COGS 100 000, прибыль 20 000
    sale_06 = client.get(f"/api/sales/{_sale_id(client, '2026-12-06')}/breakdown").json()
    assert sale_06["cogs_kop"] == 100000
    assert sale_06["profit_kop"] == 20000

    summary = _dashboard(client)["summary"]
    assert summary["profit_kop"] == 211000
    assert summary["stock_value_kop"] == 380000

    by_sku = {p["internal_sku"]: p for p in _dashboard(client)["by_product"]}
    assert by_sku["SKU-A"]["stock_value_kop"] == 200000


def test_intermediate_date_stock_deficit_returns_422(client):
    product_a = _product_id(client, "SKU-A")

    # На 02.12 доступна только партия 01.12 (1 шт); партия 03.12 ещё не пришла,
    # хотя позже её хватило бы — FIFO обязан вернуть 422.
    resp = client.post(
        "/api/sales",
        json={
            "product_id": product_a,
            "marketplace": "ozon",
            "sold_at": "2026-12-02",
            "quantity": 2,
            "unit_price_kop": 150000,
        },
    )
    assert resp.status_code == 422

    # БД не изменилась: продаж по-прежнему 3, прибыль эталонная
    assert len(_sales(client)) == 3
    assert _dashboard(client)["summary"]["profit_kop"] == 161000


def test_period_filter_stock_as_of_date_to_and_empty_period(client):
    # Период до 05.12 включительно: одна продажа, остатки на конец 05.12
    data = _dashboard(client, date_from="2026-12-01", date_to="2026-12-05")
    summary = data["summary"]
    assert summary["revenue_kop"] == 300000
    assert summary["cogs_kop"] == 180000
    assert summary["stock_value_kop"] == 500000
    assert summary["stock_qty"] == 7
    assert summary["margin_pct"] == 21.67

    # Период до 04.12: продаж нет, остатки = все закупки
    data = _dashboard(client, date_from="2026-12-01", date_to="2026-12-04")
    summary = data["summary"]
    assert summary["revenue_kop"] == 0
    assert summary["margin_pct"] is None
    assert summary["stock_value_kop"] == 680000
    assert summary["stock_qty"] == 9

    # Инвертированный период → 422
    resp = client.get("/api/dashboard", params={"date_from": "2026-12-10", "date_to": "2026-12-01"})
    assert resp.status_code == 422


def test_manual_sales_allow_multiple_null_external_id(client):
    product_b = _product_id(client, "SKU-B")

    # Две ручные продажи подряд: external_op_id = NULL у обеих —
    # UNIQUE(marketplace, external_op_id) не должен срабатывать на NULL.
    for sold_at in ("2026-12-08", "2026-12-09"):
        resp = client.post(
            "/api/sales",
            json={
                "product_id": product_b,
                "marketplace": "wb",
                "sold_at": sold_at,
                "quantity": 1,
                "unit_price_kop": 100000,
            },
        )
        assert resp.status_code == 201, resp.text

    assert len(_sales(client)) == 5
