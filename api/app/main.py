from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator

from app.api.generation import router as generation_router
from app.api.health import router as health_router
from app.api.history import router as history_router
from app.core.config import get_settings
from app.core.exceptions import PromptValidationError, TaskQueueUnavailableError
from app.core.logging import configure_logging
from app.core.redis import create_redis
from app.db.session import close_engine, init_engine
from app.ml.generator import ModelUnavailableError, TextGenerator

configure_logging()
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Управление жизненным циклом
    app.state.db_engine = init_engine(settings)
    app.state.redis = create_redis(settings)
    await app.state.redis.ping()
    app.state.generator = TextGenerator(settings)
    app.state.generator.load()
    try:
        yield
    finally:
        # Graceful Shutdown
        app.state.generator.close()
        await app.state.redis.aclose()
        await close_engine()


app = FastAPI(title=settings.project_name, lifespan=lifespan)
app.include_router(generation_router)
app.include_router(history_router)
app.include_router(health_router)

# Метрики Prometheus
Instrumentator().instrument(app).expose(app, endpoint="/metrics")


@app.exception_handler(PromptValidationError)
async def prompt_validation_error_handler(_: Request, exc: PromptValidationError) -> JSONResponse:
    # Обработка ошибок
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": "invalid_prompt", "detail": str(exc)},
    )


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Обработка ошибок
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"error": "validation_error", "detail": exc.errors()},
    )


@app.exception_handler(ModelUnavailableError)
async def model_unavailable_error_handler(_: Request, exc: ModelUnavailableError) -> JSONResponse:
    # Обработка ошибок
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"error": "model_unavailable", "detail": str(exc)},
    )


@app.exception_handler(TaskQueueUnavailableError)
async def queue_unavailable_error_handler(_: Request, exc: TaskQueueUnavailableError) -> JSONResponse:
    # Обработка ошибок
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"error": "queue_unavailable", "detail": str(exc)},
    )


@app.exception_handler(Exception)
async def generic_error_handler(_: Request, exc: Exception) -> JSONResponse:
    # Обработка ошибок
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "internal_error", "detail": "Внутренняя ошибка сервиса"},
    )
