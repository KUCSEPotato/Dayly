from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from app.core.config import BACKEND_DIR, get_settings


def test_v031_upgrade_preserves_rows_links_sequence_and_policy(tmp_path,monkeypatch):
    url=f"sqlite:///{tmp_path/'old.db'}"
    monkeypatch.setenv('DATABASE_URL',url); get_settings.cache_clear()
    config=Config(str(BACKEND_DIR/'alembic.ini'))
    engine=create_engine(url)
    try:
        command.upgrade(config,'0006')
        with engine.begin() as c:
            c.exec_driver_sql("INSERT INTO tasks(id,title,task_type,scheduled_date,is_completed,created_at,updated_at) VALUES (7,'old','daily','2026-12-24',0,'2026-12-24','2026-12-24'),(999,'deleted','daily','2026-12-24',0,'2026-12-24','2026-12-24')")
            c.exec_driver_sql("DELETE FROM tasks WHERE id=999")
            c.exec_driver_sql("INSERT INTO tags(id,name,normalized_name,color,created_at,updated_at) VALUES(1,'tag','tag','#648ca6','2026-12-24','2026-12-24')")
            c.exec_driver_sql("INSERT INTO task_tags(task_id,tag_id) VALUES(7,1)")
            names=[n for n in inspect(c).get_table_names() if n!='alembic_version']
            columns={n:[x['name'] for x in inspect(c).get_columns(n)] for n in names}
            before={n:c.execute(text(f'SELECT * FROM {n}')).all() for n in names}
        command.upgrade(config,'head'); command.upgrade(config,'head'); command.check(config)
        with engine.begin() as c:
            for name in names:
                assert c.execute(text(f"SELECT {','.join(columns[name])} FROM {name}")).all()==before[name]
            assert c.exec_driver_sql('PRAGMA integrity_check').scalar()=='ok'
            assert c.exec_driver_sql('PRAGMA foreign_key_check').all()==[]
            assert c.exec_driver_sql('SELECT parent_task_id FROM tasks').scalar() is None
            c.exec_driver_sql("INSERT INTO tasks(title,task_type,is_completed,created_at,updated_at) VALUES('persistent','daily',0,'2026-12-24','2026-12-24')")
            assert c.exec_driver_sql('SELECT max(id) FROM tasks').scalar()>999
            assert any(fk['referred_table']=='tasks' for fk in inspect(c).get_foreign_keys('tasks'))
    finally:
        engine.dispose(); get_settings.cache_clear()
