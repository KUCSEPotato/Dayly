from datetime import UTC, date, datetime, timedelta
from unittest.mock import patch

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR, get_settings
from app.core.periods import PeriodKind, resolve_period
from app.models import ExperienceGrant, GrowthPolicy, RetrospectiveSnapshot, TaskEvent
from app.schemas.retrospective import SnapshotRead
from app.schemas.tag import TagCreate
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.growth import GrowthService
from app.services.retrospective_aggregation import RetrospectiveAggregator
from app.services.retrospectives import RetrospectiveService
from app.services.tags import TagService
from app.services.tasks import TaskService


def test_upgrade_preserves_v030_data_snapshots_and_cutover(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'v030.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    engine = create_engine(url)
    old = datetime(2026, 11, 2, 1, tzinfo=UTC)
    try:
        command.upgrade(config, "0005")
        with Session(engine, expire_on_commit=False) as session:
            tag = TagService(session).create(TagCreate(name="기존 태그"))
            with patch("app.services.tasks.utc_now", return_value=old):
                service = TaskService(session, date(2026, 11, 2))
                task = service.create(TaskCreate(title="기존 완료", task_type="deadline", due_date=date(2026, 11, 3), tag_ids=[tag.id]))
                task_id = task.id
                service.update(task_id, TaskUpdate(is_completed=True))
                daily = service.create(TaskCreate(title="기존 Daily", scheduled_date=date(2026, 11, 2)))
                service.update(daily.id, TaskUpdate(is_completed=True))
            values = RetrospectiveAggregator(session).aggregate(resolve_period(PeriodKind.DAILY, date(2026, 11, 4), date(2026, 11, 2)))
            del values["data"]["deadline_analytics"]
            values["data"].update(activity={"unique_completed_tasks": 1, "task_ids": [daily.id]}, xp_policy={"version": "v0.2.1-provisional"})
            snap = RetrospectiveSnapshot(kind="daily", period_start=date(2026, 11, 2), period_end=date(2026, 11, 3), created_at=old + timedelta(days=2), xp_total=10, **values)
            session.add(snap)
            session.add(ExperienceGrant(dedup_key=f"task:{daily.id}:first", task_id=daily.id, amount=10,
                reason="TASK_COMPLETED", earned_date=date(2026, 11, 2), occurred_at=old, created_at=old, policy_version="v0.2.1-provisional"))
            session.commit()
            frozen = SnapshotRead.model_validate(snap).model_dump(mode="json", exclude_unset=True)
        with engine.connect() as connection:
            names = [name for name in inspect(connection).get_table_names() if name != "alembic_version"]
            before = {name: connection.execute(text(f"SELECT * FROM {name}")).all() for name in names}
        earliest = datetime.now(UTC)
        command.upgrade(config, "head")
        latest = datetime.now(UTC)
        command.check(config)
        with engine.connect() as connection:
            for name in names:
                assert connection.execute(text(f"SELECT * FROM {name}")).all() == before[name]
            assert connection.exec_driver_sql("PRAGMA integrity_check").scalar() == "ok"
            assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
        with Session(engine, expire_on_commit=False) as session:
            policy = session.get(GrowthPolicy, 1)
            original_policy = (policy.deadline_started_at, policy.deadline_after_event_id)
            assert earliest <= policy.deadline_started_at <= latest
            assert policy.deadline_after_event_id == 4
            snapshot = RetrospectiveService(session, latest).detail(snap.id)
            assert SnapshotRead.model_validate(snapshot).model_dump(mode="json", exclude_unset=True) == frozen
        command.upgrade(config, "head")
        engine.dispose()
        with Session(engine, expire_on_commit=False) as session:
            policy = session.get(GrowthPolicy, 1)
            assert (policy.deadline_started_at, policy.deadline_after_event_id) == original_policy
            session.rollback()
            with patch("app.services.tasks.utc_now", return_value=latest + timedelta(seconds=1)):
                service = TaskService(session, date(2026, 12, 22))
                service.update(task_id, TaskUpdate(is_completed=False))
                service.update(task_id, TaskUpdate(is_completed=True))
            GrowthService(session, latest + timedelta(seconds=2)).summary()
            assert session.scalar(select(ExperienceGrant).where(ExperienceGrant.task_id == task_id)) is None
        with pytest.raises(RuntimeError, match="event history"):
            command.downgrade(config, "0005")
    finally:
        engine.dispose()
        get_settings.cache_clear()
