import asyncio
import logging
import time

from celery import states
from celery.exceptions import CeleryError
from celery.result import AsyncResult
from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect, status

from app.core.config import get_settings
from app.core.exceptions import PromptValidationError, TaskQueueUnavailableError
from app.schemas.generation import GenerateAcceptedResponse, GenerateRequest, TaskStatusResponse
from app.tasks.celery_app import celery_app
from app.tasks.generation import generate_text_task

router = APIRouter(tags=["generation"])
logger = logging.getLogger(__name__)
settings = get_settings()


@router.post(
    "/generate",
    response_model=GenerateAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def generate_text(request: Request, payload: GenerateRequest) -> GenerateAcceptedResponse:
    started = time.perf_counter()
    # Логирование
    logger.info("request_received endpoint=/generate prompt_chars=%s", len(payload.prompt))
    if not payload.prompt.strip():
        raise PromptValidationError("Промпт не должен состоять только из пробелов")

    try:
        # Асинхронная очередь задач
        task = generate_text_task.delay(payload.model_dump())
    except CeleryError as exc:
        logger.exception("task_enqueue_failed")
        raise TaskQueueUnavailableError("Очередь задач временно недоступна") from exc

    logger.info("response_sent endpoint=/generate duration_seconds=%.3f", time.perf_counter() - started)
    public_prefix = settings.public_api_prefix.rstrip("/")
    public_base = str(request.base_url).rstrip("/")
    return GenerateAcceptedResponse(
        task_id=task.id,
        status_url=f"{public_base}{public_prefix}/tasks/{task.id}",
        websocket_url=f"{public_base.replace('http', 'ws', 1)}{public_prefix}/ws/tasks/{task.id}",
    )


@router.get("/tasks/{task_id}", response_model=TaskStatusResponse, name="get_task_status")
async def get_task_status(task_id: str) -> TaskStatusResponse:
    # Асинхронная очередь задач
    # Stateless архитектура
    result = AsyncResult(task_id, app=celery_app)
    return _status_response(task_id, result)


@router.websocket("/ws/tasks/{task_id}", name="watch_task_status")
async def watch_task_status(websocket: WebSocket, task_id: str) -> None:
    # WebSocket статус задачи
    # Stateless архитектура
    await websocket.accept()
    try:
        while True:
            result = AsyncResult(task_id, app=celery_app)
            await websocket.send_json(_status_response(task_id, result).model_dump(mode="json"))
            if result.state in {states.SUCCESS, states.FAILURE, states.REVOKED}:
                break
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        logger.info("websocket_disconnected task_id=%s", task_id)


def _status_response(task_id: str, result: AsyncResult) -> TaskStatusResponse:
    if result.state == states.SUCCESS:
        payload = result.result or {}
        return TaskStatusResponse(
            task_id=task_id,
            state="SUCCESS",
            result=payload.get("result"),
            inference_time_seconds=payload.get("inference_time_seconds"),
            created_at=payload.get("created_at"),
        )
    if result.state == states.FAILURE:
        return TaskStatusResponse(task_id=task_id, state="FAILURE", error=str(result.result))
    if result.state not in {"PENDING", "STARTED", "RETRY", "REVOKED"}:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Неизвестное состояние задачи")
    return TaskStatusResponse(task_id=task_id, state=result.state)
