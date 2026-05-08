from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from core.config import settings
from models.schemas import JobRecord


class JobStore:
    def __init__(self) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._lock = threading.Lock()

    def create(self, job_id: str, filename: str) -> JobRecord:
        job = JobRecord(id=job_id, filename=filename)
        with self._lock:
            self._jobs[job_id] = job
        self._persist(job)
        return job

    def get(self, job_id: str) -> JobRecord | None:
        with self._lock:
            job = self._jobs.get(job_id)
        if job:
            return job

        path = self._result_path(job_id)
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        loaded = JobRecord(**data)
        with self._lock:
            self._jobs[job_id] = loaded
        return loaded

    def update(self, job_id: str, **changes: Any) -> JobRecord:
        with self._lock:
            job = self._jobs[job_id]
            data = job.model_dump()
            data.update(changes)
            data["updated_at"] = datetime.now()
            updated = JobRecord(**data)
            self._jobs[job_id] = updated
        self._persist(updated)
        return updated

    def attach_result(self, job_id: str, result: dict[str, Any]) -> JobRecord:
        return self.update(
            job_id,
            status="completed",
            progress=100,
            stage="解析完成",
            error=None,
            result=result,
        )

    def fail(self, job_id: str, error: str) -> JobRecord:
        return self.update(job_id, status="failed", stage="解析失败", error=error)

    def list_recent(self) -> list[JobRecord]:
        with self._lock:
            jobs = list(self._jobs.values())
        return sorted(jobs, key=lambda item: item.created_at, reverse=True)

    def _persist(self, job: JobRecord) -> None:
        self._result_path(job.id).write_text(
            json.dumps(job.model_dump(mode="json"), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    @staticmethod
    def _result_path(job_id: str) -> Path:
        return settings.RESULT_DIR / f"{job_id}.json"


job_store = JobStore()
