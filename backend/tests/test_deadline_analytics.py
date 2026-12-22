from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import event, select

from app.core.periods import PeriodKind, resolve_period
from app.models import HistoryCoverage, TaskEvent
from app.schemas.task import TaskCreate, TaskUpdate
from app.schemas.tag import TagCreate
from app.schemas.retrospective import SnapshotRead
from app.services.deadline_analytics import DeadlineAnalyticsService
from app.services.retrospectives import RetrospectiveService
from app.services.tags import TagService
from app.services.task_history import TaskHistoryService
from app.services.tasks import TaskService


def at(day, time="12:00:00"):
    return datetime.fromisoformat(f"{day}T{time}+09:00").astimezone(UTC)


@pytest.fixture
def story(database, monkeypatch):
    with database() as session:
        session.get(HistoryCoverage, 1).started_at = at("2025-01-01", "00:00:00")
        session.commit()

    def write(when, task_id=None, delete=False, **fields):
        stamp = at(when) if isinstance(when, str) else when
        monkeypatch.setattr("app.services.tasks.utc_now", lambda: stamp)
        with database() as session:
            service = TaskService(session, stamp.astimezone(ZoneInfo("Asia/Seoul")).date())
            if task_id is None:
                return service.create(TaskCreate(task_type="deadline", title=fields.pop("title", "데드라인"), **fields)).id
            if delete:
                service.delete(task_id)
            else:
                service.update(task_id, TaskUpdate(**fields))
            return task_id
    return write


def analyze(database, start="2026-12-14", kind="weekly"):
    period = resolve_period(PeriodKind(kind), date(2027, 1, 2), date.fromisoformat(start))
    with database() as session:
        return DeadlineAnalyticsService(TaskHistoryService(session), session.get(HistoryCoverage, 1).started_at).build(period)


def tag(database, name):
    with database() as session:
        return TagService(session).create(TagCreate(name=name)).id


def test_spec_weekly_example_and_next_week_early_completion(story, database):
    for due, completed in [("2026-12-16", "2026-12-14"), ("2026-12-18", "2026-12-18"),
                           ("2026-12-19", "2026-12-20"), ("2026-12-27", "2026-12-20")]:
        task = story("2026-12-13", due_date=due)
        story(completed, task, is_completed=True)
    result = analyze(database)
    assert result["data_status"] == "FULL"
    assert result["summary"] == dict(registered=0, completed=4, due_occurrences=3, on_time=2,
        on_time_rate=66.7, new_overdue=1, unresolved_overdue=0, average_early_days=1.0, extension_count=0, extension_days=0)
    assert analyze(database, "2026-12-21")["summary"]["on_time_rate"] == 100
    assert analyze(database, "2026-12-21")["summary"]["completed"] == 0
    assert len(result["insights"]) <= 3
    assert analyze(database) == result


@pytest.mark.parametrize("completed,rate,overdue", [("23:59:59.999999", 100, 0), ("00:00:00", 0, 1)])
def test_exclusive_midnight_completion(completed, rate, overdue, story, database):
    task = story("2026-12-14", due_date="2026-12-16")
    day = "2026-12-16" if completed.startswith("23") else "2026-12-17"
    story(at(day, completed), task, is_completed=True)
    result = analyze(database, "2026-12-16", "daily")
    assert result["summary"]["on_time_rate"] == rate
    assert result["summary"]["new_overdue"] == overdue
    assert result["summary"]["completed"] == (1 if rate else 0)


def test_extension_before_and_after_due_preserves_occurrences(story, database):
    task = story("2026-12-14", due_date="2026-12-15")
    story("2026-12-15", task, due_date="2026-12-16")
    story("2026-12-17", task, due_date="2026-12-19")
    story("2026-12-18", task, is_completed=True)
    result = analyze(database)
    assert result["summary"]["due_occurrences"] == 2
    assert result["summary"]["on_time_rate"] == 50
    assert result["summary"]["new_overdue"] == 1
    assert result["summary"]["unresolved_overdue"] == 0
    assert result["summary"]["extension_count"] == 2
    assert result["summary"]["extension_days"] == 4
    assert len({row["occurrence_id"] for row in result["occurrences"]}) == 2


def test_multiple_extensions_shortening_noop_and_return_to_prior_due(story, database):
    task = story("2026-12-14", due_date="2026-12-15")
    for due in ["2026-12-18", "2026-12-20", "2026-12-19", "2026-12-19", "2026-12-15"]:
        story("2026-12-14", task, due_date=due)
    result = analyze(database)
    assert result["summary"]["extension_count"] == 2
    assert result["summary"]["extension_days"] == 5
    assert result["summary"]["due_occurrences"] == 1
    with database() as session:
        assert len(list(session.scalars(select(TaskEvent)))) == 5
    story("2026-12-17", task, due_date="2026-12-18")
    story("2026-12-19", task, due_date="2026-12-15")
    assert analyze(database)["summary"]["due_occurrences"] == 2


@pytest.mark.parametrize("cancel_day,expected", [("2026-12-15", 0), ("2026-12-17", 100)])
def test_cancel_before_vs_after_due(story, database, cancel_day, expected):
    task = story("2026-12-14", due_date="2026-12-16")
    story("2026-12-14", task, is_completed=True)
    story(cancel_day, task, is_completed=False)
    result = analyze(database)
    assert result["summary"]["completed"] == 1
    assert result["summary"]["on_time_rate"] == expected
    assert result["summary"]["unresolved_overdue"] == 1
    assert result["completed_tasks"][0]["final_state"] == "incomplete"


def test_repeat_completion_unique_and_completed_due_change(story, database):
    task = story("2026-12-14", due_date="2026-12-16")
    story("2026-12-14", task, is_completed=True)
    story("2026-12-15", task, is_completed=False)
    story("2026-12-16", task, is_completed=True)
    story("2026-12-18", task, due_date="2026-12-20")
    result = analyze(database)
    assert result["summary"]["completed"] == 1
    assert result["summary"]["due_occurrences"] == result["summary"]["on_time"] == 2
    assert result["summary"]["average_early_days"] == 2.0
    assert result["completed_tasks"][0]["early_days"] == 2


@pytest.mark.parametrize("completed,delete_day,total,ontime", [
    (False, "2026-12-15", 0, 0), (True, "2026-12-15", 1, 1),
    (False, "2026-12-17", 1, 0), (True, "2026-12-17", 1, 1),
])
def test_deletion_before_and_after_due(story, database, completed, delete_day, total, ontime):
    task = story("2026-12-14", due_date="2026-12-16")
    if completed:
        story("2026-12-14", task, is_completed=True)
    story(delete_day, task, delete=True)
    result = analyze(database)
    assert result["summary"]["due_occurrences"] == total
    assert result["summary"]["on_time"] == ontime
    assert result["summary"]["unresolved_overdue"] == 0
    assert result["summary"]["completed"] == int(completed)
    if completed:
        assert result["completed_tasks"][0]["final_state"] == "deleted"


def test_backdated_due_assignment_does_not_invent_past_failures(story, database):
    task = story("2026-12-17", due_date="2026-12-10")
    assert analyze(database, "2026-12-10", "daily")["summary"]["due_occurrences"] == 0
    current = analyze(database, "2026-12-17", "daily")
    assert current["summary"]["new_overdue"] == 1
    assert current["occurrences"][0]["attribution_date"] == "2026-12-17"
    story("2026-12-18", task, due_date="2026-12-12")
    assert analyze(database)["summary"]["new_overdue"] == 2


def test_new_overdue_and_old_unresolved_are_distinct(story, database):
    story("2026-12-01", due_date="2026-12-02")
    result = analyze(database)
    assert result["summary"]["new_overdue"] == 0
    assert result["summary"]["unresolved_overdue"] == 1
    assert result["summary"]["on_time_rate"] is None
    assert result["summary"]["average_early_days"] is None


@pytest.mark.parametrize("start,kind,due,completed", [
    ("2026-12-31", "daily", "2026-12-31", "2026-12-31"),
    ("2026-12-31", "monthly", "2026-12-31", "2026-12-31"),
    ("2028-02-29", "monthly", "2028-02-29", "2028-02-28"),
    ("2027-01-01", "weekly", "2027-01-03", "2027-01-01"),
])
def test_period_end_month_year_and_leap_day(story, database, start, kind, due, completed):
    task = story("2026-01-01", due_date=due)
    story(completed, task, is_completed=True)
    result = analyze(database, start, kind)
    assert result["summary"]["on_time_rate"] == 100
    assert result["summary"]["completed"] == 1


def test_date_max_and_true_empty_are_safe(story, database):
    result = analyze(database)
    assert result["data_status"] == "FULL"
    assert result["summary"]["on_time_rate"] is None and result["insights"] == []
    story("2026-12-14", due_date="9999-12-31")
    assert analyze(database)["summary"]["due_occurrences"] == 0


def test_event_time_tags_multitag_untagged_and_combined_change(story, database):
    a, b = tag(database, "Research"), tag(database, "Python")
    task = story("2026-12-14", due_date="2026-12-15", tag_ids=[a])
    story("2026-12-15", task, due_date="2026-12-18", tag_ids=[b], is_completed=True)
    story("2026-12-16", task, tag_ids=[a, b])
    result = analyze(database)
    rows = {row["tag_id"]: row for row in result["tag_statistics"]}
    assert rows[a]["registered"] == 1 and rows[a]["completed"] == 0
    assert rows[b]["registered"] == 0 and rows[b]["completed"] == 1
    assert rows[b]["extension_days"] == 3 and rows[a]["extension_count"] == 0
    assert rows[a]["on_time"] == rows[b]["on_time"] == result["summary"]["on_time"] == 1
    assert result["completed_tasks"][0]["tags"][0]["id"] == b
    story("2026-12-19", task, tag_ids=[])
    assert analyze(database)["tag_statistics"] == result["tag_statistics"]
    untagged = story("2026-12-14", due_date="2026-12-15")
    story("2026-12-15", untagged, is_completed=True)
    assert next(row for row in analyze(database)["tag_statistics"] if row["tag_id"] is None)["on_time"] == 1


def test_recompletion_unique_per_tag_without_inflating_global_count(story, database):
    a, b = tag(database, "A"), tag(database, "B")
    task = story("2026-12-14", due_date="2026-12-20", tag_ids=[a])
    story("2026-12-14", task, is_completed=True)
    story("2026-12-15", task, is_completed=False, tag_ids=[b])
    story("2026-12-16", task, is_completed=True)
    result = analyze(database)
    assert result["summary"]["completed"] == 1
    assert [row["completed"] for row in result["tag_statistics"]] == [1, 1]


def test_future_events_cannot_change_past_results_and_snapshot_is_immutable(story, database):
    task = story("2026-12-14", due_date="2026-12-16", title="당시 제목")
    story("2026-12-15", task, is_completed=True)
    before = analyze(database)
    with database() as session:
        snapshot = RetrospectiveService(session, at("2026-12-21")).list(PeriodKind.WEEKLY, date(2026, 12, 14)).items[0]
        frozen = snapshot.model_dump(mode="json", exclude_unset=True)
    story("2026-12-22", task, title="미래 제목", due_date="2026-12-30", is_completed=False)
    story("2026-12-23", task, delete=True)
    assert analyze(database) == before
    with database() as session:
        record = RetrospectiveService(session, at("2027-01-01")).detail(snapshot.id)
        assert SnapshotRead.model_validate(record).model_dump(mode="json", exclude_unset=True) == frozen
        assert record.data["deadline_analytics"] == before


@pytest.mark.parametrize("fault", ["missing_creation", "missing_tags", "missing_timestamp", "broken_chain", "baseline"])
def test_partial_histories_never_present_false_zeroes(story, database, fault):
    task = story("2026-12-14", due_date="2026-12-16")
    with database() as session:
        original = session.scalar(select(TaskEvent).where(TaskEvent.task_id == task)).after_state.copy()
        original["id"] = 999
        if fault == "missing_tags":
            original.pop("tags")
        if fault == "missing_timestamp":
            original.pop("created_at")
        first = TaskEvent(task_id=999, event_type="BASELINE" if fault == "baseline" else "UPDATED" if fault == "missing_creation" else "CREATED",
            before_state=original.copy() if fault == "missing_creation" else None, after_state=original, occurred_at=at("2026-12-14"))
        session.add(first)
        if fault == "broken_chain":
            session.add(TaskEvent(task_id=999, event_type="UPDATED", before_state={**original, "title": "lost"},
                after_state={**original, "title": "changed"}, occurred_at=at("2026-12-15")))
        session.commit()
    result = analyze(database)
    assert result["data_status"] == "PARTIAL"
    assert all(value is None for value in result["summary"].values())
    assert result["insights"] == [] and result["coverage"]["incomplete_task_ids"] == [999]
    assert analyze(database, "2026-12-13", "daily")["data_status"] == "FULL"
    with database() as session:
        snapshot = RetrospectiveService(session, at("2026-12-21")).list(PeriodKind.WEEKLY, date(2026, 12, 14)).items[0]
        assert snapshot.data.deadline_analytics.data_status == "PARTIAL"


def test_unavailable_and_partial_period_coverage(story, database):
    with database() as session:
        session.get(HistoryCoverage, 1).started_at = at("2026-12-16")
        session.commit()
    assert analyze(database)["data_status"] == "PARTIAL"
    assert analyze(database, "2026-12-15", "daily")["data_status"] == "UNAVAILABLE"
    assert analyze(database, "2026-12-17", "daily")["data_status"] == "FULL"


def test_insights_are_deterministic_ties_are_not_ranked_and_max_three(story, database):
    a, b = tag(database, "A"), tag(database, "B")
    task = story("2026-12-14", due_date="2026-12-16", tag_ids=[a, b])
    story("2026-12-15", task, is_completed=True)
    result = analyze(database)
    assert result["insights"][-1] == "A, B 태그의 데드라인을 모두 기한 내에 완료했어요."
    assert len(result["insights"]) == 3
    assert result == analyze(database)


def test_one_event_read_no_current_task_or_tag_lookup(story, database):
    for _ in range(10):
        story("2026-12-14", due_date="2026-12-16")
    statements = []
    def capture(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement)
    engine = database.kw["bind"]
    event.listen(engine, "before_cursor_execute", capture)
    try:
        analyze(database)
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert sum("FROM task_events" in sql for sql in statements) == 1
    assert all("FROM tasks" not in sql and "FROM tags" not in sql for sql in statements)
