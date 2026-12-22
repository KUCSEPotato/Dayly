from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.tag import TagRead
from app.schemas.task import TaskRead


class DeadlineSummary(BaseModel):
    registered: int | None
    completed: int | None
    due_occurrences: int | None
    on_time: int | None
    on_time_rate: float | None
    new_overdue: int | None
    unresolved_overdue: int | None
    average_early_days: float | None
    extension_count: int | None
    extension_days: int | None


class DeadlineCoverage(BaseModel):
    recording_started_at: datetime
    incomplete_task_ids: list[int]


class DeadlineCompletion(BaseModel):
    task_id: int
    event_id: int
    title: str
    tags: list[TagRead]
    due_date: date
    completed_at: datetime
    early_days: int
    result: Literal["on_time", "late"]
    final_state: Literal["completed", "incomplete", "deleted"]


class DeadlineOccurrence(BaseModel):
    occurrence_id: str
    task_id: int
    set_at: datetime
    due_date: date
    closed_at: datetime
    attribution_date: date
    result: Literal["on_time", "overdue"]
    completed_at: datetime | None
    early_days: int | None
    title: str
    tags: list[TagRead]


class DeadlineExtension(BaseModel):
    task_id: int
    event_id: int
    occurred_at: datetime
    before_date: date
    after_date: date
    days: int
    tags: list[TagRead]


class DeadlineTagStatistics(BaseModel):
    tag_id: int | None
    name: str
    color: str | None
    registered: int
    completed: int
    due_occurrences: int
    on_time: int
    on_time_rate: float | None
    new_overdue: int
    average_early_days: float | None
    extension_count: int
    extension_days: int


class DeadlineAnalytics(BaseModel):
    schema_version: Literal["v0.3.1"]
    data_status: Literal["FULL", "PARTIAL", "UNAVAILABLE"]
    coverage: DeadlineCoverage
    summary: DeadlineSummary
    completed_tasks: list[DeadlineCompletion]
    occurrences: list[DeadlineOccurrence]
    overdue_occurrences: list[DeadlineOccurrence]
    unresolved_overdue_tasks: list[TaskRead]
    extension_summary: list[DeadlineExtension]
    tag_statistics: list[DeadlineTagStatistics]
    insights: list[str]
