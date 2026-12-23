from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import settings

DATABASE_URL = settings.database_url

if settings.db_use_nullpool:
    # Только для тестов (DB_USE_NULLPOOL=true в tests/conftest.py):
    # соединение создаётся и закрывается внутри текущего event loop —
    # иначе пул переиспользует asyncpg-соединения, привязанные к чужому
    # loop (TestClient portal / asyncio.run) → зависания.
    engine = create_async_engine(DATABASE_URL, echo=False, poolclass=NullPool)
else:
    engine = create_async_engine(DATABASE_URL, echo=False)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
