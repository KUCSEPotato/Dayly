from datetime import date, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, or_, select, func, case
from sqlalchemy.orm import Session

from app.core.clock import seoul_day_bounds, utc_now
from app.core.task_types import TaskType
from app.core.errors import DomainError
from app.models.task import Task
from app.models.tag import Tag
from app.models.task_event import EventType, TaskEvent
from app.schemas.task import TaskCreate, TaskRead, TaskUpdate, TaskView
from app.services.policy import ensure_accessible
from app.services.task_history import TaskHistoryService
from app.services.transactions import write_transaction


class TaskService:
    """Owns task rules and write transactions. No FastAPI/HTTP objects here."""

    def __init__(self, session: Session, today: date):
        self.session = session
        self.today = today

    def decorate(self, tasks, states=None):
        result = [TaskView.model_validate(task) for task in tasks]
        if states is not None:
            parents = {task.id: task for task in states}
            counts = {}
            for child in states:
                if child.parent_task_id:
                    total, done = counts.get(child.parent_task_id, (0, 0))
                    counts[child.parent_task_id] = total + 1, done + int(child.is_completed)
        else:
            parent_ids = {task.parent_task_id for task in result if task.parent_task_id}
            parents = {task.id: task for task in self.session.scalars(select(Task).where(Task.id.in_(parent_ids)))} if parent_ids else {}
            ids = [task.id for task in result if task.task_type == TaskType.DEADLINE]
            counts = {pid: (total, done) for pid, total, done in self.session.execute(
                select(Task.parent_task_id, func.count(Task.id), func.sum(case((Task.is_completed, 1), else_=0)))
                .where(Task.parent_task_id.in_(ids)).group_by(Task.parent_task_id))} if ids else {}
        for task in result:
            parent = parents.get(task.parent_task_id)
            if parent:
                task.parent_title = parent.title
                task.parent_due_date = parent.due_date
            if task.task_type == TaskType.DEADLINE:
                task.total_subtasks, task.completed_subtasks = counts.get(task.id, (0, 0))
                task.progress_percent = round(task.completed_subtasks / task.total_subtasks * 100, 1) if task.total_subtasks else None
        return result

    def list_for_date(self, day: date):
        ensure_accessible(day, self.today)
        # Editable dated tasks must match the current state used by writes and
        # dashboard statistics, including dates within the recent-seven-day window.
        dated = list(self.session.scalars(select(Task).where(Task.task_type == TaskType.DAILY,
                     Task.scheduled_date == day).order_by(Task.created_at, Task.id)))
        if day < self.today:
            states = TaskHistoryService(self.session).reconstruct(seoul_day_bounds(day)[1])
            dated_ids = {task.id for task in dated}
            persistent = [task for task in states if task.task_type == TaskType.DAILY
                and task.scheduled_date is None and task.id not in dated_ids
                and (not task.is_completed or (task.completed_at is not None
                     and task.completed_at.astimezone(ZoneInfo("Asia/Seoul")).date() == day))]
            # Only read-only persistent rows use historical state and parent metadata.
            return self.decorate(dated) + self.decorate(persistent, states)
        visible = Task.is_completed.is_(False)
        if day == self.today:
            start, end = seoul_day_bounds(day)
            visible = or_(visible, and_(Task.completed_at >= start, Task.completed_at < end))
        persistent = list(self.session.scalars(select(Task).where(
            Task.task_type == TaskType.DAILY, Task.scheduled_date.is_(None), visible).order_by(Task.created_at, Task.id)))
        return self.decorate(dated + persistent)

    def candidates(self, query="", day=None, tag_id=None):
        statement = select(Task).where(Task.task_type == TaskType.DAILY)
        if query:
            statement = statement.where(Task.title.contains(query, autoescape=True))
        if day:
            statement = statement.where(Task.scheduled_date == day)
        if tag_id:
            statement = statement.where(Task.tags.any(Tag.id == tag_id))
        return self.decorate(list(self.session.scalars(statement.order_by(Task.id).limit(100))))

    def subtasks(self, parent_id):
        parent = self.session.get(Task, parent_id)
        if not parent or parent.task_type != TaskType.DEADLINE:
            raise DomainError("invalid_parent", "부모 데드라인을 찾을 수 없습니다.")
        return self.decorate(list(self.session.scalars(select(Task).where(Task.parent_task_id == parent_id).order_by(Task.id))))

    def _parent_rules(self, task_id, task_type, parent_id, day, action, now, check_date=True):
        if parent_id is None:
            return
        parent = self.session.get(Task, parent_id)
        if task_type != TaskType.DAILY or task_id == parent_id or not parent or parent.task_type != TaskType.DEADLINE:
            raise DomainError("invalid_parent", "Daily 작업은 존재하는 Deadline에만 연결할 수 있습니다.")
        if check_date and day and day > parent.due_date:
            if action is None:
                raise DomainError("parent_deadline", "선택한 날짜가 상위 작업의 기한을 초과합니다.")
            if action == "extend":
                before = self._snapshot(parent)
                parent.due_date, parent.updated_at = day, now
                self.session.flush()
                self._record(parent, EventType.UPDATED, before, now, "DEADLINE_CHANGE")

    def list_deadlines(self, day: date | None = None) -> list[Task] | list[TaskRead]:
        if day is not None and day < self.today:
            end, _ = seoul_day_bounds(day + timedelta(days=1))
            seoul = ZoneInfo("Asia/Seoul")
            states = TaskHistoryService(self.session).reconstruct(end)
            return self.decorate(sorted(
                (task for task in states if task.task_type == TaskType.DEADLINE
                 and (task.completed_at is None or task.completed_at.astimezone(seoul).date() == day)),
                key=lambda task: (task.due_date, task.id),
            ), states)

        statement = select(Task).where(Task.task_type == TaskType.DEADLINE)
        if day is not None:
            visible = Task.is_completed.is_(False)
            if day == self.today:
                start, end = seoul_day_bounds(day)
                visible = or_(visible, and_(Task.completed_at >= start, Task.completed_at < end))
            statement = statement.where(visible)
        return self.decorate(list(self.session.scalars(statement.order_by(Task.due_date, Task.id))))

    def create(self, data: TaskCreate) -> Task:
        if data.task_type == TaskType.DAILY and data.scheduled_date:
            ensure_accessible(data.scheduled_date, self.today)
        with self._transaction():
            now = utc_now()
            self._parent_rules(None, data.task_type, data.parent_task_id, data.scheduled_date, data.deadline_action, now)
            task = Task(**data.model_dump(exclude={"tag_ids", "deadline_action", "confirm_parent_change"}), tags=self._tags(data.tag_ids),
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

    def _get(self, task_id: int, relationship_only=False) -> Task:
        task = self.session.scalar(
            select(Task).where(Task.id == task_id).with_for_update()
            .execution_options(populate_existing=True)
        )
        if task is None:
            raise DomainError("task_not_found", "할 일을 찾을 수 없습니다.")
        if task.task_type == TaskType.DAILY and task.scheduled_date and not relationship_only:
            ensure_accessible(task.scheduled_date, self.today)
        return task

    def update(self, task_id: int, data: TaskUpdate) -> Task:
        with self._transaction():
            task = self._get(task_id, data.model_fields_set <= {"parent_task_id", "confirm_parent_change", "deadline_action"})
            date_field = "due_date" if task.task_type == TaskType.DAILY else "scheduled_date"
            if date_field in data.model_fields_set:
                raise DomainError("invalid_task_date", "할 일 유형에 맞는 날짜를 입력해 주세요.")
            changes = {key: value for key, value in data.model_dump(exclude_unset=True).items()
                       if key not in {"tag_ids", "deadline_action", "confirm_parent_change"} and getattr(task, key) != value}
            if "tag_ids" in data.model_fields_set:
                tags = self._tags(data.tag_ids)
                if [tag.id for tag in task.tags] != [tag.id for tag in tags]:
                    changes["tags"] = tags
            if not changes:
                return task
            if changes.get("scheduled_date"):
                ensure_accessible(changes["scheduled_date"], self.today)
            if "parent_task_id" in changes and task.parent_task_id is not None and not data.confirm_parent_change:
                raise DomainError("parent_confirmation", "기존 부모 연결을 변경하려면 확인이 필요합니다.")
            if "scheduled_date" in changes and changes["scheduled_date"] is None and task.is_completed:
                raise DomainError("completed_unschedule", "완료한 작업의 날짜를 해제할 수 없습니다.")
            before = self._snapshot(task)
            now = utc_now()
            self._parent_rules(task.id, task.task_type, changes.get("parent_task_id", task.parent_task_id),
                               changes.get("scheduled_date", task.scheduled_date), data.deadline_action, now,
                               check_date=bool({"parent_task_id", "scheduled_date"} & changes.keys()))
            kind = EventType.UPDATED
            if "is_completed" in changes:
                kind = EventType.COMPLETED if changes["is_completed"] else EventType.UNCOMPLETED
                task.completed_at = now if changes["is_completed"] else None
            for key, value in changes.items():
                setattr(task, key, value)
            task.updated_at = now
            self.session.flush()
            reason = "DEADLINE_CHANGE" if "due_date" in changes else None
            if "parent_task_id" in changes:
                reason = "PARENT_DATE_CHANGED" if "scheduled_date" in changes else "PARENT_CHANGED"
            elif "scheduled_date" in changes and (before["scheduled_date"] is None or task.scheduled_date is None):
                reason = "DATE_ASSIGNED" if task.scheduled_date else "DATE_CLEARED"
            self._record(task, kind, before, now, reason)
        return task

    def postpone(self, task_id: int, target_date: date | None = None, deadline_action: str | None = None) -> Task:
        with self._transaction():
            task = self._get(task_id)
            if task.task_type == TaskType.DEADLINE:
                raise DomainError("deadline_postpone", "데드라인은 수정 화면에서 완료 기한을 바꿔 주세요.")
            if task.scheduled_date is None:
                raise DomainError("persistent_postpone", "지속형 작업에는 날짜 지정 기능을 사용해 주세요.")
            if task.is_completed:
                raise DomainError("task_completed", "완료된 할 일은 미룰 수 없습니다.")
            if target_date is None and task.scheduled_date == date.max:
                raise DomainError("date_limit", "더 이상 미룰 수 없는 날짜입니다.")
            target_date = target_date or task.scheduled_date + timedelta(days=1)
            if target_date <= task.scheduled_date:
                raise DomainError("invalid_postpone_date", "기존 예정 날짜보다 이후의 날짜를 선택해 주세요.")
            before = self._snapshot(task)
            self._parent_rules(task.id, task.task_type, task.parent_task_id, target_date, deadline_action, utc_now())
            task.scheduled_date = target_date
            task.updated_at = utc_now()
            self.session.flush()
            self._record(task, EventType.UPDATED, before, task.updated_at, "POSTPONED")
        return task

    def delete(self, task_id: int) -> None:
        with self._transaction():
            task = self._get(task_id)
            for child in self.session.scalars(select(Task).where(Task.parent_task_id == task_id)).all():
                before = self._snapshot(child)
                child.parent_task_id = None
                child.updated_at = utc_now()
                self.session.flush()
                self._record(child, EventType.UPDATED, before, child.updated_at, "PARENT_DELETED")
            self._record(task, EventType.DELETED, self._snapshot(task), utc_now())
            self.session.delete(task)
