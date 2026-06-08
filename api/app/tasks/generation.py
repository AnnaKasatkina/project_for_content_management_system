import logging
import asyncio

from celery import Task
from celery.signals import worker_shutdown

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db import session as db_session
from app.services.history import create_history_item
from app.ml.generator import GenerationParams, TextGenerator
from app.tasks.celery_app import celery_app

configure_logging()
logger = logging.getLogger(__name__)
settings = get_settings()


class GeneratorTask(Task):
    _generator: TextGenerator | None = None

    @property
    def generator(self) -> TextGenerator:
        if self._generator is None:
            self._generator = TextGenerator(settings)
            self._generator.load()
        return self._generator

    def close_generator(self) -> None:
        # Graceful Shutdown
        if self._generator is not None:
            self._generator.close()
            self._generator = None


@celery_app.task(bind=True, base=GeneratorTask, name="generate_text")
def generate_text_task(self: GeneratorTask, payload: dict) -> dict:
    # Асинхронная очередь задач
    logger.info("task_generation_started task_id=%s", self.request.id)
    text, inference_time = self.generator.generate(
        GenerationParams(
            prompt=payload["prompt"],
            creativity=payload["creativity"],
            max_tokens=payload["max_tokens"],
        )
    )
    logger.info("task_generation_finished task_id=%s", self.request.id)
    history = asyncio.run(_save_history(payload, text, inference_time))
    return {
        "result": text,
        "inference_time_seconds": inference_time,
        "created_at": history["created_at"],
    }


async def _save_history(payload: dict, result: str, inference_time: float) -> dict:
    if db_session.engine is None:
        db_session.init_engine(settings)
    if db_session.SessionLocal is None:
        raise RuntimeError("Database session factory is not initialized")
    async with db_session.SessionLocal() as session:
        item = await create_history_item(
            session,
            prompt=payload["prompt"],
            result=result,
            creativity=payload["creativity"],
            max_tokens=payload["max_tokens"],
            inference_time_seconds=inference_time,
            model_name=settings.model_name,
        )
        return {"id": item.id, "created_at": item.created_at.isoformat()}


@worker_shutdown.connect
def close_worker_resources(**_: object) -> None:
    # Graceful Shutdown
    task = celery_app.tasks.get("generate_text")
    if isinstance(task, GeneratorTask):
        task.close_generator()
