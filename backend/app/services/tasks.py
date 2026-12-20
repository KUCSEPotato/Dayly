from datetime import date, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.core.clock import seoul_day_bounds, utc_now
from app.core.task_types import TaskType
from app.core.errors import DomainError
from app.models.task import Task
from app.models.tag import Tag
from app.models.task_event import EventType, TaskEvent
from app.schemas.task import TaskCreate, TaskRead, TaskUpdate
from app.services.policy import ensure_accessible
from app.services.task_history import TaskHistoryService
from app.services.transactions import write_transaction


class TaskService:
    """Owns task rules and write transactions. No FastAPI/HTTP objects here."""

    def __init__(self, session: Session, today: date):
        self.session = session
        self.today = today

    def list_for_date(self, day: date) -> list[Task]:
        ensure_accessible(day, self.today)
        return list(self.session.scalars(
            select(Task).where(Task.task_type == TaskType.DAILY, Task.scheduled_date == day)
            .order_by(Task.created_at, Task.id)
        ))

    def list_deadlines(self, day: date | None = None) -> list[Task] | list[TaskRead]:
        if day is not None and day < self.today:
            end, _ = seoul_day_bounds(day + timedelta(days=1))
            seoul = ZoneInfo("Asia/Seoul")
            states = TaskHistoryService(self.session).reconstruct(end)
            return sorted(
                (task for task in states if task.task_type == TaskType.DEADLINE
                 and (task.completed_at is None or task.completed_at.astimezone(seoul).date() == day)),
                key=lambda task: (task.due_date, task.id),
            )

        statement = select(Task).where(Task.task_type == TaskType.DEADLINE)
        if day is not None:
            visible = Task.is_completed.is_(False)
            if day == self.today:
                start, end = seoul_day_bounds(day)
                visible = or_(visible, and_(Task.completed_at >= start, Task.completed_at < end))
            statement = statement.where(visible)
        return list(self.session.scalars(statement.order_by(Task.due_date, Task.id)))

    def create(self, data: TaskCreate) -> Task:
        if data.task_type == TaskType.DAILY:
            ensure_accessible(data.scheduled_date, self.today)
        with self._transaction():
            now = utc_now()
            task = Task(**data.model_dump(exclude={"tag_ids"}), tags=self._tags(data.tag_ids),
                        created_at=now, updated_at=now)
            self.session.add(task)
            self.session.flush()  # Obtain the DB-generated ID before taking the snapshot.
            self._record(task, EventType.CREATED, None, now)
        return task

    def _transaction(self):
        return write_transaction(self.session)

    @staticmethod
    def _snapshot(task: Task) -> dict:
        return TaskRead.model_validate(task).model_dump(mode="json")

    def _record(self, task: Task, kind: EventType, before: dict | None, occurred_at,
                change_reason: str | None = None) -> None:
        self.session.add(TaskEvent(
            task_id=task.id, event_type=kind, before_state=before,
            after_state=None if kind == EventType.DELETED else self._snapshot(task),
            occurred_at=occurred_at,
            change_reason=change_reason,
        ))

    def _tags(self, tag_ids: list[int]) -> list[Tag]:
        ids = set(tag_ids)
        tags = list(self.session.scalars(select(Tag).where(Tag.id.in_(ids)).order_by(Tag.id))) if ids else []
        if len(tags) != len(ids):
            raise DomainError("tag_not_found", "선택한 태그를 찾을 수 없습니다. 태그 목록을 다시 확인해 주세요.")
        return tags

    def _get(self, task_id: int) -> Task:
        task = self.session.scalar(
            select(Task).where(Task.id == task_id).with_for_update()
            .execution_options(populate_existing=True)
        )
        if task is None:
            raise DomainError("task_not_found", "할 일을 찾을 수 없습니다.")
        if task.task_type == TaskType.DAILY:
            ensure_accessible(task.scheduled_date, self.today)
        return task

    def update(self, task_id: int, data: TaskUpdate) -> Task:
        with self._transaction():
            task = self._get(task_id)
            date_field = "due_date" if task.task_type == TaskType.DAILY else "scheduled_date"
            if date_field in data.model_fields_set:
                raise DomainError("invalid_task_date", "할 일 유형에 맞는 날짜를 입력해 주세요.")
            changes = {key: value for key, value in data.model_dump(exclude_unset=True).items()
                       if key != "tag_ids" and getattr(task, key) != value}
            if "tag_ids" in data.model_fields_set:
                tags = self._tags(data.tag_ids)
                if [tag.id for tag in task.tags] != [tag.id for tag in tags]:
                    changes["tags"] = tags
            if not changes:
                return task
            if "scheduled_date" in changes:
                ensure_accessible(changes["scheduled_date"], self.today)
            before = self._snapshot(task)
            now = utc_now()
            kind = EventType.UPDATED
            if "is_completed" in changes:
                kind = EventType.COMPLETED if changes["is_completed"] else EventType.UNCOMPLETED
                task.completed_at = now if changes["is_completed"] else None
            for key, value in changes.items():
                setattr(task, key, value)
            task.updated_at = now
            self.session.flush()
            reason = "DEADLINE_CHANGE" if "due_date" in changes else None
            self._record(task, kind, before, now, reason)
        return task

    def postpone(self, task_id: int, target_date: date | None = None) -> Task:
        with self._transaction():
            task = self._get(task_id)
            if task.task_type == TaskType.DEADLINE:
                raise DomainError("deadline_postpone", "데드라인은 수정 화면에서 완료 기한을 바꿔 주세요.")
            if task.is_completed:
                raise DomainError("task_completed", "완료된 할 일은 미룰 수 없습니다.")
            if target_date is None and task.scheduled_date == date.max:
                raise DomainError("date_limit", "더 이상 미룰 수 없는 날짜입니다.")
            target_date = target_date or task.scheduled_date + timedelta(days=1)
            if target_date <= task.scheduled_date:
                raise DomainError("invalid_postpone_date", "기존 예정 날짜보다 이후의 날짜를 선택해 주세요.")
            before = self._snapshot(task)
            task.scheduled_date = target_date
            task.updated_at = utc_now()
            self.session.flush()
            self._record(task, EventType.UPDATED, before, task.updated_at, "POSTPONED")
        return task

    def delete(self, task_id: int) -> None:
        with self._transaction():
            task = self._get(task_id)
            self._record(task, EventType.DELETED, self._snapshot(task), utc_now())
            self.session.delete(task)
