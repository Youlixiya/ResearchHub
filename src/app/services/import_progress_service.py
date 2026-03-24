from datetime import datetime, timedelta, timezone
from threading import Lock


class ImportProgressService:
    _store: dict[str, dict[str, object]] = {}
    _lock = Lock()
    _ttl = timedelta(hours=6)

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def _cleanup() -> None:
        now = ImportProgressService._now()
        expired = [
            key
            for key, value in ImportProgressService._store.items()
            if isinstance(value.get("updated_at"), datetime) and now - value["updated_at"] > ImportProgressService._ttl
        ]
        for key in expired:
            ImportProgressService._store.pop(key, None)

    @staticmethod
    def init(progress_id: str, message: str = "准备导入任务") -> None:
        with ImportProgressService._lock:
            ImportProgressService._cleanup()
            ImportProgressService._store[progress_id] = {
                "progress_id": progress_id,
                "percent": 0,
                "step": "init",
                "message": message,
                "done": False,
                "error": "",
                "updated_at": ImportProgressService._now(),
            }

    @staticmethod
    def update(progress_id: str, percent: int, step: str, message: str) -> None:
        with ImportProgressService._lock:
            existing = ImportProgressService._store.setdefault(
                progress_id,
                {
                    "progress_id": progress_id,
                    "percent": 0,
                    "step": "init",
                    "message": "准备导入任务",
                    "done": False,
                    "error": "",
                    "updated_at": ImportProgressService._now(),
                },
            )
            existing.update(
                {
                    "percent": max(0, min(percent, 100)),
                    "step": step,
                    "message": message,
                    "updated_at": ImportProgressService._now(),
                }
            )

    @staticmethod
    def done(progress_id: str, message: str = "导入完成") -> None:
        with ImportProgressService._lock:
            existing = ImportProgressService._store.setdefault(
                progress_id,
                {
                    "progress_id": progress_id,
                    "percent": 0,
                    "step": "init",
                    "message": "准备导入任务",
                    "done": False,
                    "error": "",
                    "updated_at": ImportProgressService._now(),
                },
            )
            existing.update(
                {
                    "percent": 100,
                    "step": "done",
                    "message": message,
                    "done": True,
                    "error": "",
                    "updated_at": ImportProgressService._now(),
                }
            )

    @staticmethod
    def fail(progress_id: str, message: str) -> None:
        with ImportProgressService._lock:
            existing = ImportProgressService._store.setdefault(
                progress_id,
                {
                    "progress_id": progress_id,
                    "percent": 0,
                    "step": "init",
                    "message": "准备导入任务",
                    "done": False,
                    "error": "",
                    "updated_at": ImportProgressService._now(),
                },
            )
            existing.update(
                {
                    "step": "failed",
                    "done": True,
                    "error": message,
                    "message": message,
                    "updated_at": ImportProgressService._now(),
                }
            )

    @staticmethod
    def get(progress_id: str) -> dict[str, object] | None:
        with ImportProgressService._lock:
            ImportProgressService._cleanup()
            data = ImportProgressService._store.get(progress_id)
            if data is None:
                return None
            return dict(data)
