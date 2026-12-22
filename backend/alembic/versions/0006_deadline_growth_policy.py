"""Persist the non-retroactive deadline XP cutover without touching existing data."""
from datetime import UTC, datetime

from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    policy = op.create_table(
        "growth_policy", sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("deadline_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deadline_after_event_id", sa.Integer(), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_growth_policy_singleton"),
    )
    # Both time and an ID watermark protect against imported/future-dated old events.
    watermark = op.get_bind().scalar(sa.text("SELECT coalesce(max(id), 0) FROM task_events"))
    op.bulk_insert(policy, [{"id": 1, "deadline_started_at": datetime.now(UTC),
                            "deadline_after_event_id": watermark}])


def downgrade():
    # An empty installation can round-trip. Once deadline history exists, preserve
    # the policy boundary just as 0005 preserves the meaning of deadline events.
    events = op.get_bind().execute(sa.text("SELECT before_state, after_state FROM task_events"))
    import json
    for before, after in events:
        for value in (before, after):
            state = json.loads(value) if isinstance(value, str) else value
            if state and state.get("task_type") == "deadline":
                raise RuntimeError("Deadline event history requires preserving the XP policy cutover; restore a backup to downgrade")
    op.drop_table("growth_policy")
