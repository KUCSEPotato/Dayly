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
        import json
        from types import SimpleNamespace
        state = dict(id=1, title="기존 완료", description=None, task_type="deadline", scheduled_date=None,
                     due_date="2026-11-03", tags=[], is_completed=False, completed_at=None,
                     created_at=old.isoformat(), updated_at=old.isoformat())
        completed = {**state, "is_completed": True, "completed_at": old.isoformat()}
        daily = {**state, "id": 2, "task_type": "daily", "due_date": None, "scheduled_date": "2026-11-02"}
        done_daily = {**daily, "is_completed": True, "completed_at": old.isoformat()}
        with engine.begin() as connection:
            for row in (completed, done_daily):
                connection.execute(text("INSERT INTO tasks (id,title,task_type,scheduled_date,due_date,is_completed,created_at,updated_at,completed_at) VALUES (:id,:title,:task_type,:scheduled_date,:due_date,1,:at,:at,:at)"), {**row, "at": old.replace(tzinfo=None).isoformat(' ')})
            for idx, (before, after) in enumerate([(None,state),(state,completed),(None,daily),(daily,done_daily)],1):
                connection.execute(text("INSERT INTO task_events (id,task_id,event_type,before_state,after_state,occurred_at) VALUES (:id,:tid,:kind,:before,:after,:at)"), dict(id=idx,tid=after['id'],kind='CREATED' if before is None else 'COMPLETED',before=json.dumps(before) if before else None,after=json.dumps(after),at=old.replace(tzinfo=None).isoformat(' ')))
            connection.execute(text("INSERT INTO experience_grants (dedup_key,task_id,amount,reason,earned_date,occurred_at,created_at,policy_version) VALUES ('task:2:first',2,10,'TASK_COMPLETED','2026-11-02',:at,:at,'v0.2.1-provisional')"), {'at':old.replace(tzinfo=None).isoformat(' ')})
        with Session(engine, expire_on_commit=False) as session:
            values = RetrospectiveAggregator(session).aggregate(resolve_period(PeriodKind.DAILY, date(2026,11,4),date(2026,11,2)))
            del values['data']['deadline_analytics']
            values['data'].update(activity={'unique_completed_tasks':1,'task_ids':[2]},xp_policy={'version':'v0.2.1-provisional'})
            snap = RetrospectiveSnapshot(kind='daily',period_start=date(2026,11,2),period_end=date(2026,11,3),created_at=old+timedelta(days=2),xp_total=10,**values)
            session.add(snap); session.commit()
            frozen = SnapshotRead.model_validate(snap).model_dump(mode='json',exclude_unset=True)
        task_id = 1
        with engine.connect() as connection:
            names = [name for name in inspect(connection).get_table_names() if name != "alembic_version"]
            columns = {name: [column["name"] for column in inspect(connection).get_columns(name)] for name in names}
            before = {name: connection.execute(text(f"SELECT * FROM {name}")).all() for name in names}
        earliest = datetime.now(UTC)
        command.upgrade(config, "head")
        latest = datetime.now(UTC)
        command.check(config)
        with engine.connect() as connection:
            for name in names:
                assert connection.execute(text(f"SELECT {','.join(columns[name])} FROM {name}")).all() == before[name]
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
