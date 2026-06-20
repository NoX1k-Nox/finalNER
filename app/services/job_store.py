"""In-memory job status registry. Stand-in for the future status webhook to UI."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    pending = 'pending'
    running = 'running'
    succeeded = 'succeeded'
    failed = 'failed'


class JobRecord(BaseModel):
    id: str
    feed_id: int
    status: JobStatus = JobStatus.pending
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    document_ids: list[int] = Field(default_factory=list)
    processed_document_ids: list[int] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)


class JobStore:
    def __init__(self) -> None:
        self._records: dict[str, JobRecord] = {}
        self._lock = threading.Lock()

    def create(self, feed_id: int, document_ids: list[int]) -> JobRecord:
        record = JobRecord(
            id=str(uuid.uuid4()),
            feed_id=feed_id,
            created_at=datetime.now(timezone.utc),
            document_ids=document_ids,
        )
        with self._lock:
            self._records[record.id] = record
        return record

    def get(self, job_id: str) -> JobRecord | None:
        with self._lock:
            return self._records.get(job_id)

    def list(self) -> list[JobRecord]:
        with self._lock:
            return list(self._records.values())

    def update(self, job_id: str, **fields: Any) -> JobRecord:
        with self._lock:
            record = self._records[job_id]
            updated = record.model_copy(update=fields)
            self._records[job_id] = updated
            return updated

    def append_processed(self, job_id: str, document_id: int) -> None:
        with self._lock:
            record = self._records[job_id]
            record.processed_document_ids.append(document_id)

    def append_error(self, job_id: str, error: str) -> None:
        with self._lock:
            record = self._records[job_id]
            record.errors.append(error)


job_store = JobStore()
