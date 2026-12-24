from datetime import UTC, date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from app.core.clock import utc_now
from app.core.task_types import TaskType
from app.db import Base


class UTCDateTime(TypeDecorator):
    """SQLite loses timezone metadata; restore UTC on reads for consistent API output."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("A timezone-aware datetime is required")
        return value.astimezone(UTC)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("length(trim(title)) > 0", name="ck_tasks_title_not_blank"),
        CheckConstraint(
            "(is_completed AND completed_at IS NOT NULL) OR "
            "(NOT is_completed AND completed_at IS NULL)",
            name="ck_tasks_completion_consistent",
        ),
        CheckConstraint(
            "(task_type = 'daily' AND due_date IS NULL) OR "
            "(task_type = 'deadline' AND scheduled_date IS NULL AND due_date IS NOT NULL)",
            name="ck_tasks_type_dates",
        ),
        CheckConstraint("parent_task_id IS NULL OR (task_type = 'daily' AND parent_task_id != id)", name="ck_tasks_parent"),
        # A deleted task ID must never refer to a different task in the event log.
        {"sqlite_autoincrement": True},
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    parent_task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id", ondelete="RESTRICT"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    task_type: Mapped[TaskType] = mapped_column(String(8), default=TaskType.DAILY, server_default="daily")
    scheduled_date: Mapped[date | None] = mapped_column(Date, index=True)
    due_date: Mapped[date | None] = mapped_column(Date)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, onupdate=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    tags: Mapped[list["Tag"]] = relationship(  # noqa: F821
        secondary="task_tags", order_by="Tag.id", lazy="selectin",
    )
