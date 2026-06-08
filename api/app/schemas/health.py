from typing import Literal

from pydantic import BaseModel, Field


class ComponentHealth(BaseModel):
    # Валидация данных
    status: Literal["ok", "error"] = Field(..., description="Статус компонента.")
    detail: str = Field(..., description="Краткое описание состояния компонента.")


class HealthResponse(BaseModel):
    # Валидация данных
    status: Literal["ok", "degraded"] = Field(..., description="Сводный статус сервиса.")
    postgres: ComponentHealth = Field(..., description="Состояние PostgreSQL.")
    redis: ComponentHealth = Field(..., description="Состояние Redis.")
    model: ComponentHealth = Field(..., description="Готовность ML-модели.")
