from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api import routes
from app.config import settings
from app.middleware import RequestContextMiddleware
from app.services.fifo import InsufficientStockError

if settings.sentry_dsn:
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        integrations=[FastApiIntegration()],
        traces_sample_rate=0.1,
    )

app = FastAPI(
    title="MP Analytics API",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)


async def rate_limit_exceeded(request: Request, exc: Exception) -> Response:
    assert isinstance(exc, RateLimitExceeded)
    return _rate_limit_exceeded_handler(request, exc)


@app.exception_handler(InsufficientStockError)
async def insufficient_stock(request: Request, exc: InsufficientStockError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


app.state.limiter = routes.limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded)
app.add_middleware(RequestContextMiddleware)
app.include_router(routes.router)

Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
