from app.tasks.celery_app import celery_app


@celery_app.task(name="tasks.export_paper")
def export_paper_task(paper_id: int, fmt: str = "pdf") -> dict[str, str]:
    # Placeholder task for LaTeX/Word export pipeline.
    return {"paper_id": str(paper_id), "format": fmt, "status": "queued"}
