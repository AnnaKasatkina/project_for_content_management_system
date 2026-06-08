from celery import Celery

from app.core.config import get_settings

settings = get_settings()

# Асинхронная очередь задач
celery_app = Celery(
    "textgen_worker",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.tasks.generation"],
)

celery_app.conf.update(
    task_track_started=True,
    task_time_limit=settings.model_inference_timeout_seconds + 10,
    task_soft_time_limit=settings.model_inference_timeout_seconds,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    # Graceful Shutdown
    worker_cancel_long_running_tasks_on_connection_loss=False,
)
