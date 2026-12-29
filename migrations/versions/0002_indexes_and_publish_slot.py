"""Indexes and unique publish-slot reservation.

Revision ID: 0002_indexes_and_publish_slot
Revises: 0001_initial
"""
from alembic import op

revision = "0002_indexes_and_publish_slot"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # IF NOT EXISTS is needed because the legacy 0001 baseline uses metadata.create_all()
    # and may have created these indexes already on a fresh database.
    op.execute("CREATE INDEX IF NOT EXISTS ix_series_created_at ON series (created_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_episodes_status ON episodes (status)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_workflow_events_created_at ON workflow_events (created_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_llm_usage_created_at ON llm_usage (created_at)")
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_episodes_scheduled_publish_at "
        "ON episodes (scheduled_publish_at) WHERE scheduled_publish_at IS NOT NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_episodes_scheduled_publish_at")
    op.execute("DROP INDEX IF EXISTS ix_llm_usage_created_at")
    op.execute("DROP INDEX IF EXISTS ix_workflow_events_created_at")
    op.execute("DROP INDEX IF EXISTS ix_episodes_status")
    op.execute("DROP INDEX IF EXISTS ix_series_created_at")
