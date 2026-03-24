from app.tasks.celery_app import celery_app


@celery_app.task(name="tasks.parse_pdf")
def parse_pdf_task(literature_id: int) -> dict[str, str]:
    # Placeholder task for async PDF parsing pipeline.
    return {"literature_id": str(literature_id), "status": "queued"}
