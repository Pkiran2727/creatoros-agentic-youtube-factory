"""Durable Temporal dispatch outbox.

Revision ID: 0003_workflow_outbox
Revises: 0002_indexes_and_publish_slot
"""
from alembic import op

revision = "0003_workflow_outbox"
down_revision = "0002_indexes_and_publish_slot"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The initial migration uses metadata.create_all(), so retain IF NOT EXISTS for
    # fresh databases while also supporting databases already at revision 0002.
    op.execute(
        "CREATE TABLE IF NOT EXISTS workflow_outbox ("
        "id VARCHAR(36) NOT NULL PRIMARY KEY, "
        "workflow_id VARCHAR(180) NOT NULL UNIQUE, "
        "workflow_type VARCHAR(80) NOT NULL, "
        "args JSONB NOT NULL, "
        "task_queue VARCHAR(120) NOT NULL, "
        "status VARCHAR(20) NOT NULL, "
        "attempts INTEGER NOT NULL, "
        "run_id VARCHAR(180), "
        "last_error TEXT NOT NULL, "
        "next_attempt_at TIMESTAMP WITH TIME ZONE NOT NULL, "
        "created_at TIMESTAMP WITH TIME ZONE NOT NULL)"
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_workflow_outbox_status ON workflow_outbox (status)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_workflow_outbox_next_attempt_at ON workflow_outbox (next_attempt_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_workflow_outbox_created_at ON workflow_outbox (created_at)")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS workflow_outbox")
