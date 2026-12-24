from datetime import date
from typing import Annotated

from fastapi import APIRouter, Path, Query, Response, status

from app.api.dependencies import TaskServiceDependency
from app.schemas.task import TaskCreate, TaskPostpone, TaskRead, TaskUpdate, TaskView

router = APIRouter(prefix="/tasks", tags=["Tasks"])
TaskId = Annotated[int, Path(gt=0)]


@router.get("", response_model=list[TaskView], response_model_exclude_unset=True)
def list_tasks(service: TaskServiceDependency, day: Annotated[date, Query(alias="date")]):
    return service.list_for_date(day)


@router.get("/deadlines", response_model=list[TaskView], response_model_exclude_unset=True)
def list_deadlines(service: TaskServiceDependency, day: Annotated[date | None, Query(alias="date")] = None):
    return service.list_deadlines(day)


@router.get("/candidates", response_model=list[TaskView], response_model_exclude_unset=True)
def candidates(service: TaskServiceDependency, q: str = "", day: date | None = None, tag_id: int | None = None):
    return service.candidates(q, day, tag_id)


@router.get("/{task_id}/subtasks", response_model=list[TaskView], response_model_exclude_unset=True)
def subtasks(task_id: TaskId, service: TaskServiceDependency):
    return service.subtasks(task_id)


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(data: TaskCreate, service: TaskServiceDependency):
    return service.create(data)


@router.patch("/{task_id}", response_model=TaskRead)
def update_task(task_id: TaskId, data: TaskUpdate, service: TaskServiceDependency):
    return service.update(task_id, data)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: TaskId, service: TaskServiceDependency):
    service.delete(task_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{task_id}/postpone", response_model=TaskRead)
def postpone_task(task_id: TaskId, service: TaskServiceDependency, data: TaskPostpone | None = None):
    return service.postpone(task_id, data.target_date if data else None, data.deadline_action if data else None)
