from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints, model_validator

from app.core.task_types import TaskType
from app.schemas.tag import TagRead

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Description = Annotated[str, StringConstraints(max_length=5000)]
TagId = Annotated[int, Field(gt=0, strict=True)]


def validate_due_date(value):
    if value is None or type(value) is date:
        return value
    if isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
            if parsed.isoformat() == value:
                return parsed
        except ValueError:
            pass
    raise ValueError("완료 기한은 YYYY-MM-DD 형식의 날짜로 입력해 주세요.")


DueDate = Annotated[date, BeforeValidator(validate_due_date)]


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    description: Description | None = None
    task_type: TaskType = TaskType.DAILY
    scheduled_date: date | None = None
    due_date: DueDate | None = None
    tag_ids: list[TagId] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.task_type == TaskType.DAILY:
            if self.scheduled_date is None or self.due_date is not None:
                raise ValueError("일일 할 일에는 예정 날짜만 입력해 주세요.")
        elif self.due_date is None or self.scheduled_date is not None:
            raise ValueError("데드라인에는 완료 기한만 입력해 주세요.")
        return self


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    description: Description | None = None
    scheduled_date: date | None = None
    due_date: DueDate | None = None
    is_completed: bool | None = None
    tag_ids: list[TagId] | None = None

    @model_validator(mode="after")
    def validate_patch(self):
        if not self.model_fields_set:
            raise ValueError("수정할 필드를 하나 이상 입력해 주세요.")
        for field in ("title", "scheduled_date", "due_date", "is_completed", "tag_ids"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field}에는 null을 사용할 수 없습니다.")
        return self


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    task_type: TaskType = TaskType.DAILY
    scheduled_date: date | None
    due_date: date | None = None
    is_completed: bool
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
    tags: list[TagRead] = Field(default_factory=list)


class TaskPostpone(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_date: date | None = None

    @model_validator(mode="after")
    def validate_target(self):
        if "target_date" in self.model_fields_set and self.target_date is None:
            raise ValueError("target_date에는 null을 사용할 수 없습니다.")
        return self
