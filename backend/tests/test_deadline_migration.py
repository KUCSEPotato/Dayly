from datetime import date

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core.config import BACKEND_DIR, get_settings
from app.schemas.task import TaskCreate
from app.services.tasks import TaskService


def test_0005_preserves_tag_links_and_deleted_id_high_water(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'old.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    engine = create_engine(url)
    try:
        command.upgrade(config, "0004")
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO tasks (id,title,scheduled_date,is_completed,created_at,updated_at,completed_at) "
                "VALUES (11,'오래된 일','2026-11-02',1,'2026-11-02','2026-11-02','2026-11-02'), "
                "(99,'삭제한 일','2026-11-02',0,'2026-11-02','2026-11-02',NULL)"
            )
            connection.exec_driver_sql(
                "INSERT INTO tags (id,name,normalized_name,color,created_at,updated_at) "
                "VALUES (2,'Python','python','#648ca6','2026-11-02','2026-11-02')"
            )
            connection.exec_driver_sql("INSERT INTO task_tags (task_id,tag_id) VALUES (11,2)")
            connection.exec_driver_sql("DELETE FROM tasks WHERE id=99")
        command.upgrade(config, "head")
        command.check(config)
        with engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA foreign_key_check").all() == []
            assert connection.execute(text("SELECT id,task_type,due_date,completed_at FROM tasks")).all() == [
                (11, "daily", None, "2026-11-02")
            ]
            assert connection.execute(text("SELECT task_id,tag_id FROM task_tags")).all() == [(11, 2)]
        day = date(2026, 11, 2)
        with Session(engine, expire_on_commit=False) as session:
            deadline = TaskService(session, day).create(TaskCreate(title="신규", task_type="deadline", due_date=day))
            assert deadline.id > 99
            TaskService(session, day).delete(deadline.id)
        with pytest.raises(RuntimeError, match="event history"):
            command.downgrade(config, "0004")
    finally:
        engine.dispose()
        get_settings.cache_clear()
