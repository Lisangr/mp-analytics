"""Общая конфигурация pytest.

Включает NullPool для asyncpg ДО импорта app.*: тесты работают в разных
event loop (портал TestClient и asyncio.run в test_fifo), а обычный пул
переиспользовал бы соединения, привязанные к чужому loop → зависания.
В проде DB_USE_NULLPOOL не выставляется — там обычный пул соединений.
"""

import os

os.environ.setdefault("DB_USE_NULLPOOL", "true")
