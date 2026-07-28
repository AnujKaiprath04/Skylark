from celery import Celery
from app.core.config import settings

# Initialize Celery app
celery_app = Celery(
    "bi_worker",
    broker=f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/0",
    backend=f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/0"
)

# Optional configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
)

# Auto-discover tasks in tasks package
celery_app.autodiscover_tasks(["app.tasks.tasks"])
