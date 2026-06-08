from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class GenerateRequest(BaseModel):
    # Валидация данных
    prompt: str = Field(
        ...,
        min_length=3,
        max_length=4000,
        description="Текстовый промпт для генерации продолжения.",
        examples=["Напиши короткое описание проекта на FastAPI."],
    )
    creativity: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Уровень случайности генерации от 0.0 до 1.0.",
        examples=[0.6],
    )
    max_tokens: int = Field(
        default=96,
        ge=8,
        le=256,
        description="Максимальное количество новых токенов.",
        examples=[96],
    )

    model_config = ConfigDict(extra="forbid")


class GenerateAcceptedResponse(BaseModel):
    # Валидация данных
    task_id: str = Field(..., description="Идентификатор фоновой задачи Celery.")
    status_url: str = Field(..., description="REST endpoint для polling статуса задачи.")
    websocket_url: str = Field(..., description="WebSocket endpoint для отслеживания статуса.")


class TaskStatusResponse(BaseModel):
    # Валидация данных
    task_id: str = Field(..., description="Идентификатор задачи.")
    state: Literal["PENDING", "STARTED", "SUCCESS", "FAILURE", "RETRY", "REVOKED"] = Field(
        ...,
        description="Состояние задачи Celery.",
    )
    result: str | None = Field(default=None, description="Сгенерированный текст, если задача завершена.")
    error: str | None = Field(default=None, description="Текст ошибки, если задача завершилась неуспешно.")
    inference_time_seconds: float | None = Field(
        default=None,
        description="Время инференса в секундах.",
    )
    created_at: datetime | None = Field(default=None, description="Время создания записи истории.")


class HistoryItemResponse(BaseModel):
    # Валидация данных
    id: int = Field(..., description="ID записи истории.")
    prompt: str = Field(..., description="Исходный промпт.")
    result: str = Field(..., description="Результат генерации.")
    creativity: float = Field(..., description="Параметр случайности.")
    max_tokens: int = Field(..., description="Лимит токенов.")
    inference_time_seconds: float = Field(..., description="Время инференса в секундах.")
    created_at: datetime = Field(..., description="Дата и время генерации.")

    model_config = ConfigDict(from_attributes=True)
