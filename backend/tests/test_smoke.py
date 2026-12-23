import asyncio

import httpx

from app.main import app


def test_health_endpoint_without_db():
    """ASGITransport не запускает lifespan — БД не нужна."""

    async def run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/health")
            assert resp.status_code == 200
            assert resp.json() == {"status": "ok"}

            docs = await client.get("/api/docs")
            assert docs.status_code == 200

    asyncio.run(run())
