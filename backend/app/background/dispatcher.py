from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from fastapi import BackgroundTasks


class JobType(StrEnum):
    DOCUMENT_PROCESSING = "document_processing"
    CONVERSATION_IMPORT = "conversation_import"
    MEMORY_EXTRACTION = "memory_extraction"
    DATASET_GENERATION = "dataset_generation"
    LARGE_EXPORT = "large_export"


@dataclass
class JobDispatchResult:
    job_id: UUID
    job_type: JobType
    queued_at: datetime


class BackgroundJobDispatcher:
    """Abstraction for queuing long-running tasks (FastAPI BackgroundTasks now; worker queue later)."""

    def __init__(self, background_tasks: BackgroundTasks) -> None:
        self._tasks = background_tasks

    def dispatch(
        self,
        job_type: JobType,
        handler: Callable[..., Awaitable[Any]],
        *args: Any,
        **kwargs: Any,
    ) -> JobDispatchResult:
        job_id = uuid4()
        self._tasks.add_task(handler, *args, **kwargs)
        return JobDispatchResult(
            job_id=job_id,
            job_type=job_type,
            queued_at=datetime.now(UTC),
        )
