"""Capture article changes before the CSV import."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Slot creation cannot follow writes in the same transaction. It can
    # survive a failed upgrade, so reuse the slot on a retry.
    with op.get_context().autocommit_block():
        op.execute(
            """
            SELECT pg_create_logical_replication_slot('articles_slot', 'pgoutput')
            WHERE NOT EXISTS (
                SELECT 1 FROM pg_replication_slots WHERE slot_name = 'articles_slot'
            )
            """
        )

    # Commit the publication together with the Alembic revision.
    op.execute("CREATE PUBLICATION articles_pub FOR TABLE articles")


def downgrade() -> None:
    op.execute(
        """
        SELECT pg_drop_replication_slot(slot_name)
        FROM pg_replication_slots WHERE slot_name = 'articles_slot'
        """
    )
    op.execute("DROP PUBLICATION articles_pub")
