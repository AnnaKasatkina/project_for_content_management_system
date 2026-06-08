from fastapi import APIRouter, Request, Response, status
from sqlalchemy import select

from app.schemas.health import ComponentHealth, HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(request: Request, response: Response) -> HealthResponse:
    # API Health Check
    postgres = await _check_postgres(request)
    redis = await _check_redis(request)
    model = _check_model(request)
    overall = "ok" if all(component.status == "ok" for component in [postgres, redis, model]) else "degraded"
    if overall != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(status=overall, postgres=postgres, redis=redis, model=model)


async def _check_postgres(request: Request) -> ComponentHealth:
    try:
        async with request.app.state.db_engine.connect() as connection:
            await connection.execute(select(1))
        return ComponentHealth(status="ok", detail="PostgreSQL доступен")
    except Exception as exc:
        return ComponentHealth(status="error", detail=f"PostgreSQL недоступен: {exc}")


async def _check_redis(request: Request) -> ComponentHealth:
    try:
        await request.app.state.redis.ping()
        return ComponentHealth(status="ok", detail="Redis доступен")
    except Exception as exc:
        return ComponentHealth(status="error", detail=f"Redis недоступен: {exc}")


def _check_model(request: Request) -> ComponentHealth:
    if request.app.state.generator.ready:
        return ComponentHealth(status="ok", detail="ML-модель готова")
    return ComponentHealth(status="error", detail="ML-модель не готова")
