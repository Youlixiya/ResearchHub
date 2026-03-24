from datetime import timedelta

from celery import Celery

from app.core.config import settings

celery_app = Celery("researchhub", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(task_serializer="json", result_serializer="json", accept_content=["json"])

celery_app.conf.beat_schedule = {
    "sync-siliconflow-chat-models": {
        "task": "tasks.sync_siliconflow_chat_models",
        "schedule": timedelta(hours=max(1, settings.llm_models_sync_interval_hours)),
    },
}

# 注册任务模块
import app.tasks.llm_models_sync  # noqa: E402, F401
import app.tasks.paper_export  # noqa: E402, F401
