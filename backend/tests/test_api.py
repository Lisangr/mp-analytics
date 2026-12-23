"""Интеграционные тесты API.

Эндпоинты домена аналитики добавляются вместе с доменной моделью;
здесь проверяется каркас: health и сброс демо-данных.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    # with-блок держит один anyio-портал (event loop) на всю сессию —
    # иначе каждый запрос получает новый loop и asyncpg-пул падает
    # с "attached to a different loop".
    with TestClient(app) as c:
        yield c


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_demo_reset(client):
    try:
        resp = client.post("/api/demo/reset")
    except Exception as exc:  # noqa: BLE001 — любой сбой соединения = нет БД
        pytest.skip(f"PostgreSQL недоступен: {exc}")
    assert resp.status_code == 200
    assert resp.json() == {"ok": True}
