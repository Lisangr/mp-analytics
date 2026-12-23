from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Конфигурация приложения строго через переменные окружения / .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://app:app_secret_password@db:5432/mp_analytics"
    data_dir: str = "/app/data"
    sentry_dsn: str | None = None
    rate_limit_enabled: bool = True
    # NullPool нужен только в тестах: pytest использует разные event loop
    # (TestClient portal / asyncio.run), а пул asyncpg привязывает
    # соединения к loop их создания. В проде держим обычный пул.
    db_use_nullpool: bool = False


settings = Settings()
