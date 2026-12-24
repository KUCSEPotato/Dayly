"""One-level task relationships and persistent Daily tasks."""
from alembic import op
import sqlalchemy as sa
revision = '0007'
down_revision = '0006'
branch_labels = depends_on = None

def upgrade():
    connection = op.get_bind()
    sqlite = connection.dialect.name == 'sqlite'
    high = None
    if sqlite:
        if connection.exec_driver_sql('PRAGMA foreign_keys').scalar():
            raise RuntimeError('Disable foreign keys on migration connection before rebuilding tasks')
        high = connection.execute(sa.text("SELECT seq FROM sqlite_sequence WHERE name='tasks'")).scalar()
        if not connection.connection.driver_connection.in_transaction:
            connection.exec_driver_sql('BEGIN')
    with op.batch_alter_table('tasks', table_kwargs={'sqlite_autoincrement': True}) as batch:
        batch.add_column(sa.Column('parent_task_id', sa.Integer(), nullable=True))
        batch.create_foreign_key('fk_tasks_parent', 'tasks', ['parent_task_id'], ['id'], ondelete='RESTRICT')
        batch.create_index('ix_tasks_parent_task_id', ['parent_task_id'])
        batch.drop_constraint('ck_tasks_type_dates', type_='check')
        batch.create_check_constraint('ck_tasks_type_dates', "(task_type = 'daily' AND due_date IS NULL) OR (task_type = 'deadline' AND scheduled_date IS NULL AND due_date IS NOT NULL)")
        batch.create_check_constraint('ck_tasks_parent', "parent_task_id IS NULL OR (task_type = 'daily' AND parent_task_id != id)")
    if sqlite and high is not None:
        connection.execute(sa.text("UPDATE sqlite_sequence SET seq=max(seq,:seq) WHERE name='tasks'"), {'seq': high})
        connection.execute(sa.text("INSERT INTO sqlite_sequence(name,seq) SELECT 'tasks',:seq WHERE NOT EXISTS (SELECT 1 FROM sqlite_sequence WHERE name='tasks')"), {'seq': high})

def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM task_events")):
        raise RuntimeError('Task event history requires retaining hierarchy schema')
    with op.batch_alter_table('tasks', table_kwargs={'sqlite_autoincrement': True}) as batch:
        batch.drop_constraint('ck_tasks_parent', type_='check')
        batch.drop_constraint('fk_tasks_parent', type_='foreignkey')
        batch.drop_index('ix_tasks_parent_task_id')
        batch.drop_column('parent_task_id')
        batch.drop_constraint('ck_tasks_type_dates', type_='check')
        batch.create_check_constraint('ck_tasks_type_dates', "(task_type='daily' AND scheduled_date IS NOT NULL AND due_date IS NULL) OR (task_type='deadline' AND scheduled_date IS NULL AND due_date IS NOT NULL)")
