from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest
from sqlalchemy import event, func, select, text

from app.core.config import Settings
from app.core.periods import PeriodKind
from app.models import ExperienceGrant, GrowthPolicy, RetrospectiveSnapshot, TaskEvent
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.growth import GrowthService
from app.services.retrospectives import RetrospectiveService
from app.services.tasks import TaskService
from tests.test_deadline_analytics import at, story


@pytest.fixture
def policy(database, story):
    # A fixed installation boundary makes historical clock tests independent of wall time.
    with database() as session:
        session.execute(text("UPDATE growth_policy SET deadline_started_at=:start, deadline_after_event_id=0"),
                        {"start": at("2026-12-15", "00:00:00").replace(tzinfo=None).isoformat(" ")})
        session.commit()


def total(database, now="2026-12-21", settings=None):
    with database() as session:
        return GrowthService(session, at(now), settings).summary().total_xp


def grants(database):
    with database() as session:
        return list(session.scalars(select(ExperienceGrant).order_by(ExperienceGrant.id)))


@pytest.mark.parametrize("due", ["2026-12-10", "2026-12-16", "2026-12-20"])
def test_first_completion_same_xp_for_early_ontime_and_late(story, database, policy, due):
    task = story("2026-12-14", due_date=due)
    assert total(database) == 0
    story("2026-12-16", task, is_completed=True)
    assert total(database) == 10
    assert total(database) == 10
    assert len(grants(database)) == 1
    assert grants(database)[0].dedup_key == f"task:{task}:first"
    assert grants(database)[0].earned_date == date(2026, 12, 16)
    story("2026-12-17", task, is_completed=False)
    story("2026-12-18", task, due_date="2026-12-25", is_completed=True)
    story("2026-12-19", task, delete=True)
    database.kw["bind"].dispose()  # new connections simulate restart
    assert total(database) == 10


def test_old_first_completion_cannot_be_farmed_after_cutover(story, database, policy):
    task = story("2026-12-13", due_date="2026-12-20")
    story("2026-12-14", task, is_completed=True)
    assert total(database) == 0
    story("2026-12-16", task, is_completed=False)
    story("2026-12-17", task, is_completed=True)
    assert total(database) == 0 and grants(database) == []


def test_event_watermark_excludes_imported_future_completion(story, database, policy):
    task = story("2026-12-16", due_date="2026-12-20")
    story("2026-12-17", task, is_completed=True)
    with database() as session:
        session.execute(text("UPDATE growth_policy SET deadline_after_event_id=(SELECT max(id) FROM task_events)"))
        session.commit()
    assert total(database) == 0
    story("2026-12-18", task, is_completed=False)
    story("2026-12-19", task, is_completed=True)
    assert total(database) == 0


def test_cutover_exact_boundary_is_eligible(story, database, policy):
    task = story("2026-12-14", due_date="2026-12-16")
    story(at("2026-12-15", "00:00:00"), task, is_completed=True)
    assert total(database) == 10


def test_deadline_dates_do_not_affect_daily_bonus_and_share_cap(story, database, policy, monkeypatch):
    stamp = at("2026-12-16")
    monkeypatch.setattr("app.services.tasks.utc_now", lambda: stamp)
    with database() as session:
        service = TaskService(session, date(2026, 12, 16))
        for _ in range(9):
            task = service.create(TaskCreate(title="Daily", scheduled_date=date(2026, 12, 16)))
            service.update(task.id, TaskUpdate(is_completed=True))
    for _ in range(2):
        task = story("2026-12-16", due_date="2026-12-20")
        story("2026-12-16", task, is_completed=True)
    assert total(database) == 100
    rows = grants(database)
    assert len(rows) == 12  # 11 claims and one capped Daily bonus
    assert [row.amount for row in rows if row.reason == "DAILY_BONUS"] == [0]
    assert sum(row.amount == 0 for row in rows) == 2
    with database() as session:
        snap = RetrospectiveService(session, at("2026-12-21")).list(PeriodKind.DAILY, date(2026, 12, 16)).items[0]
        assert snap.total == snap.completed == 9 and snap.completion_rate == 100
        assert snap.data.deadline_analytics.summary.completed == 2
        assert snap.xp_total == 100


def test_existing_settings_determine_deadline_amount_and_cap(story, database, policy):
    for _ in range(2):
        task = story("2026-12-16", due_date="2026-12-20")
        story("2026-12-16", task, is_completed=True)
    settings = Settings(xp_task_points=7, xp_daily_cap=9)
    assert total(database, settings=settings) == 9
    assert [row.amount for row in grants(database)] == [7, 2]


def test_concurrent_summary_and_completion_requests_do_not_duplicate(story, database, policy, monkeypatch):
    task = story("2026-12-16", due_date="2026-12-20")
    monkeypatch.setattr("app.services.tasks.utc_now", lambda: at("2026-12-17"))
    def complete(_):
        with database() as session:
            TaskService(session, date(2026, 12, 17)).update(task, TaskUpdate(is_completed=True))
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(complete, range(3)))
        assert list(pool.map(lambda _: total(database), range(3))) == [10, 10, 10]
    assert len(grants(database)) == 1
    with database() as session:
        assert session.scalar(select(func.count()).select_from(TaskEvent).where(TaskEvent.event_type == "COMPLETED")) == 1


def test_failed_event_and_failed_ledger_transactions_roll_back(story, database, policy):
    task = story("2026-12-16", due_date="2026-12-20")
    def fail(*args):
        raise RuntimeError("intentional write failure")
    event.listen(TaskEvent, "before_insert", fail)
    try:
        with pytest.raises(RuntimeError):
            story("2026-12-17", task, is_completed=True)
    finally:
        event.remove(TaskEvent, "before_insert", fail)
    assert total(database) == 0
    story("2026-12-17", task, is_completed=True)
    event.listen(ExperienceGrant, "before_insert", fail)
    try:
        with pytest.raises(RuntimeError):
            total(database)
    finally:
        event.remove(ExperienceGrant, "before_insert", fail)
    assert grants(database) == []
    assert total(database) == 10


def test_snapshot_failure_rolls_back_new_deadline_grant(story, database, policy):
    task = story("2026-12-16", due_date="2026-12-16")
    story("2026-12-16", task, is_completed=True)
    def fail(*args):
        raise RuntimeError("snapshot failure")
    event.listen(RetrospectiveSnapshot, "before_insert", fail)
    try:
        with database() as session, pytest.raises(RuntimeError):
            RetrospectiveService(session, at("2026-12-21")).list(PeriodKind.DAILY, date(2026, 12, 16))
    finally:
        event.remove(RetrospectiveSnapshot, "before_insert", fail)
    assert grants(database) == []
    assert total(database) == 10


def test_baseline_completed_deadline_no_invented_reward(story, database, policy):
    task = story("2026-12-16", due_date="2026-12-20")
    with database() as session:
        state = session.scalar(select(TaskEvent)).after_state.copy()
        state.update(id=999, is_completed=True, completed_at=at("2026-12-16").isoformat())
        session.add(TaskEvent(task_id=999, event_type="BASELINE", before_state=None, after_state=state, occurred_at=at("2026-12-16")))
        undone = {**state, "is_completed": False, "completed_at": None}
        session.add(TaskEvent(task_id=999, event_type="UNCOMPLETED", before_state=state, after_state=undone, occurred_at=at("2026-12-17")))
        session.add(TaskEvent(task_id=999, event_type="COMPLETED", before_state=undone, after_state=state, occurred_at=at("2026-12-18")))
        session.commit()
    assert total(database) == 0


def test_preinstallation_future_dated_completion_is_never_rewarded(story, database, policy):
    task = story("2026-12-16", due_date="2026-12-30")
    story("2026-12-29", task, is_completed=True)
    with database() as session:
        session.execute(text("UPDATE growth_policy SET deadline_after_event_id=(SELECT max(id) FROM task_events)"))
        session.commit()
    story("2026-12-18", task, is_completed=False)
    story("2026-12-19", task, is_completed=True)
    assert total(database, "2026-12-20") == 0
