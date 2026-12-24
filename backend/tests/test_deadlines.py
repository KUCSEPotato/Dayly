from datetime import date, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy import event, select

from app.core.clock import seoul_day_bounds, seoul_today, utc_now
from app.main import app
from app.models import ExperienceGrant, HistoryCoverage, RetrospectiveSnapshot, TaskEvent
from app.services.task_history import TaskHistoryService
from tests.conftest import TODAY

DUE = "2026-11-04"


def create_deadline(client, **overrides):
    payload = dict(task_type="deadline", title="보고서", due_date=DUE, **overrides)
    response = client.post("/api/tasks", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def records(database, task_id):
    with database() as session:
        return list(session.scalars(select(TaskEvent).where(TaskEvent.task_id == task_id).order_by(TaskEvent.id)))


def test_deadline_crud_and_events_reuse_task_and_tags(client, database):
    tag = client.post("/api/tags", json={"name": "보고서"}).json()
    task = create_deadline(client, tag_ids=[tag["id"]])
    path = f"/api/tasks/{task['id']}"
    assert task["scheduled_date"] is None and task["is_completed"] is False
    assert client.get("/api/tasks/deadlines").json() == [{**task, "total_subtasks": 0, "completed_subtasks": 0, "progress_percent": None}]
    assert client.get(f"/api/tasks?date={DUE}").json() == []
    assert client.patch(path, json={"due_date": DUE}).json() == task
    assert len(records(database, task["id"])) == 1
    assert client.post(path + "/postpone").json()["code"] == "deadline_postpone"
    changed = client.patch(path, json={"title": "수정", "due_date": "2026-11-01", "is_completed": True}).json()
    assert changed["tags"] == task["tags"]
    assert changed["id"] == task["id"] and changed["completed_at"]
    restored = client.patch(path, json={"is_completed": False, "tag_ids": []}).json()
    assert restored["completed_at"] is None and restored["tags"] == []
    assert client.delete(path).status_code == 204
    assert client.get("/api/tasks/deadlines").json() == []
    events = records(database, task["id"])
    assert [e.event_type for e in events] == ["CREATED", "COMPLETED", "UNCOMPLETED", "DELETED"]
    assert events[1].change_reason == "DEADLINE_CHANGE"
    assert events[1].before_state == task and events[1].after_state == changed
    assert events[-1].before_state == restored and events[-1].after_state is None


@pytest.mark.parametrize("payload", [
    {"task_type": "weekly", "scheduled_date": DUE},
    {"task_type": "deadline"},
    {"task_type": "deadline", "due_date": "2026-02-30"},
    {"task_type": "deadline", "due_date": 0},
    {"task_type": "deadline", "due_date": DUE, "scheduled_date": DUE},
    {"task_type": "daily", "due_date": DUE},
    {"scheduled_date": DUE, "due_date": DUE},
])
def test_invalid_type_and_date_pairs(client, payload):
    assert client.post("/api/tasks", json={"title": "잘못된 요청", **payload}).status_code == 422


def test_patch_cannot_convert_type_or_mismatch_dates(client, database):
    task = create_deadline(client)
    daily = client.post("/api/tasks", json={"title": "Daily", "scheduled_date": DUE}).json()
    path = f"/api/tasks/{task['id']}"
    assert client.patch(path, json={"task_type": "daily"}).status_code == 422
    assert client.patch(path, json={"due_date": None}).status_code == 422
    assert client.patch(path, json={"scheduled_date": DUE}).status_code == 403
    assert client.patch(f"/api/tasks/{daily['id']}", json={"due_date": DUE}).status_code == 403
    assert len(records(database, task["id"])) == len(records(database, daily["id"])) == 1


def test_deadline_event_failure_rolls_back(client, database):
    task = create_deadline(client)
    def fail(*args):
        raise RuntimeError("event write failed")
    event.listen(TaskEvent, "before_insert", fail)
    try:
        with pytest.raises(RuntimeError, match="event write failed"):
            client.patch(f"/api/tasks/{task['id']}", json={"due_date": "2026-11-09"})
    finally:
        event.remove(TaskEvent, "before_insert", fail)
    assert client.get("/api/tasks/deadlines").json() == [{**task, "total_subtasks": 0, "completed_subtasks": 0, "progress_percent": None}]
    assert len(records(database, task["id"])) == 1


def test_deadline_visibility_uses_seoul_cutoffs_and_single_identity(client, database):
    start, end = seoul_day_bounds(TODAY)
    with patch("app.services.tasks.utc_now", return_value=start):
        task = create_deadline(client)
    task_id = task["id"]
    path = f"/api/tasks/{task_id}"
    day_url = "/api/tasks/deadlines?date="
    assert client.get(day_url + str(TODAY - timedelta(days=1))).json() == []
    for day in [TODAY, TODAY + timedelta(days=1), date(9999, 12, 31)]:
        assert [item["id"] for item in client.get(day_url + str(day)).json()] == [task_id]
    with patch("app.services.tasks.utc_now", return_value=end):
        client.patch(path, json={"is_completed": True}).raise_for_status()
    with database() as session:
        history = TaskHistoryService(session)
        assert history.reconstruct(start) == []
        assert not history.reconstruct(end)[0].is_completed
        assert history.reconstruct(end + timedelta(microseconds=1))[0].is_completed
    tomorrow = TODAY + timedelta(days=1)
    app.dependency_overrides[seoul_today] = lambda: tomorrow
    assert client.get(day_url + str(TODAY)).json()[0]["is_completed"] is False
    assert client.get(day_url + str(tomorrow)).json()[0]["is_completed"] is True
    assert client.get(day_url + str(tomorrow + timedelta(days=1))).json() == []
    with patch("app.services.tasks.utc_now", return_value=end + timedelta(hours=1)):
        client.patch(path, json={"is_completed": False}).raise_for_status()
    assert client.get(day_url + str(tomorrow + timedelta(days=1))).json()[0]["id"] == task_id


def test_deadline_excluded_from_statistics_retrospective_and_xp(client, database):
    start, end = seoul_day_bounds(TODAY)
    with database() as session:
        session.get(HistoryCoverage, 1).started_at = start - timedelta(days=1)
        session.commit()
    with patch("app.services.tasks.utc_now", return_value=start):
        daily = client.post("/api/tasks", json={"title": "Daily", "scheduled_date": str(TODAY)}).json()
        deadline = create_deadline(client)
    app.dependency_overrides[utc_now] = lambda: end
    url = f"/api/retrospectives?kind=daily&date={TODAY}"
    with patch("app.services.tasks.utc_now", return_value=start + timedelta(hours=1)):
        for task in (daily, deadline):
            client.patch(f"/api/tasks/{task['id']}", json={"is_completed": True}).raise_for_status()
    assert client.get(f"/api/stats/daily?date={TODAY}").json()["total"] == 1
    assert client.get("/api/stats/weekly").json()["completed"] == 1
    assert sum(day["total"] for day in client.get("/api/calendar?year=2026&month=11").json()["days"]) == 1
    frozen = client.get(url).json()["items"][0]
    assert frozen["total"] == frozen["completed"] == 1
    assert [task["id"] for task in frozen["data"]["completed_tasks"]] == [daily["id"]]
    assert frozen["data"]["analysis"]["tag_activity"][0]["total"] == 1
    assert frozen["xp_total"] == 30
    with database() as session:
        original = session.get(RetrospectiveSnapshot, frozen["id"]).data
        assert all(grant.task_id != deadline["id"] for grant in session.scalars(select(ExperienceGrant)))
    client.patch(f"/api/tasks/{deadline['id']}", json={"due_date": "2026-11-12"}).raise_for_status()
    assert client.get(url).json()["items"][0] == frozen
    with database() as session:
        assert session.get(RetrospectiveSnapshot, frozen["id"]).data == original
