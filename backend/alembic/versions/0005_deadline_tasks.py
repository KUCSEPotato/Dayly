"""Add deadline tasks without rewriting the event log or changing task IDs."""

from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

DATE_CONSTRAINT = "ck_tasks_type_dates"


def _change_table(upgrade: bool):
    connection = op.get_bind()
    sqlite = connection.dialect.name == "sqlite"
    high_water = None
    if sqlite:
        # The application's SQLite engine leaves FK enforcement off during batch
        # migrations so dropping the old table cannot cascade into task_tags.
        if connection.exec_driver_sql("PRAGMA foreign_keys").scalar():
            raise RuntimeError("Disable SQLite foreign keys on the migration connection before rebuilding tasks.")
        high_water = connection.execute(sa.text("SELECT seq FROM sqlite_sequence WHERE name = 'tasks'")).scalar()
        # SQLite DDL otherwise can run outside the driver's legacy transaction.
        if not connection.connection.driver_connection.in_transaction:
            connection.exec_driver_sql("BEGIN")

    options = {"table_kwargs": {"sqlite_autoincrement": True}} if sqlite else {}
    with op.batch_alter_table("tasks", **options) as batch:
        if upgrade:
            batch.add_column(sa.Column("task_type", sa.String(8), nullable=False, server_default="daily"))
            batch.add_column(sa.Column("due_date", sa.Date(), nullable=True))
            batch.alter_column("scheduled_date", existing_type=sa.Date(), nullable=True)
            batch.create_check_constraint(
                DATE_CONSTRAINT,
                "(task_type = 'daily' AND scheduled_date IS NOT NULL AND due_date IS NULL) OR "
                "(task_type = 'deadline' AND scheduled_date IS NULL AND due_date IS NOT NULL)",
            )
        else:
            batch.drop_constraint(DATE_CONSTRAINT, type_="check")
            batch.drop_column("due_date")
            batch.drop_column("task_type")
            batch.alter_column("scheduled_date", existing_type=sa.Date(), nullable=False)

    if sqlite and high_water is not None:
        # Deleted IDs remain reserved even if the old sequence exceeds MAX(id).
        connection.execute(sa.text(
            "UPDATE sqlite_sequence SET seq = max(seq, :seq) WHERE name = 'tasks'"
        ), {"seq": high_water})
        connection.execute(sa.text(
            "INSERT INTO sqlite_sequence(name, seq) SELECT 'tasks', :seq "
            "WHERE NOT EXISTS (SELECT 1 FROM sqlite_sequence WHERE name = 'tasks')"
        ), {"seq": high_water})


def upgrade():
    _change_table(upgrade=True)


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM tasks WHERE task_type = 'deadline' LIMIT 1")):
        raise RuntimeError("Downgrade would leave deadline tasks without a scheduled date.")
    # Deleted deadlines still have events that earlier application versions
    # cannot replay, so keep the database on a compatible application version.
    for before, after in op.get_bind().execute(sa.text("SELECT before_state, after_state FROM task_events").columns(
        before_state=sa.JSON(), after_state=sa.JSON()
    )):
        if any(state and state.get("task_type") == "deadline" for state in (before, after)):
            raise RuntimeError("Downgrade would make deadline event history unreadable.")
    _change_table(upgrade=False)
