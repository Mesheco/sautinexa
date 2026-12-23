"""add cloud sync

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-23 06:48:11.016704
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sync_conflicts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("church_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("record_id", sa.String(length=40), nullable=False),
        sa.Column("field", sa.String(length=40), nullable=False),
        sa.Column("theirs", sa.JSON(), nullable=False),
        sa.Column("device", sa.String(length=120), nullable=False),
        sa.Column("found_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sync_conflicts")),
        sa.UniqueConstraint(
            "church_id", "kind", "record_id", "field", name=op.f("uq_sync_conflicts_church_id")
        ),
    )
    op.create_table(
        "sync_links",
        sa.Column("church_id", sa.Uuid(), nullable=False),
        sa.Column("last_seq", sa.Integer(), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("church_id", name=op.f("pk_sync_links")),
    )
    op.create_table(
        "sync_rows",
        sa.Column("church_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("record_id", sa.String(length=40), nullable=False),
        sa.Column("data", sa.JSON(none_as_null=True), nullable=True),
        sa.PrimaryKeyConstraint("church_id", "kind", "record_id", name=op.f("pk_sync_rows")),
    )


def downgrade() -> None:
    op.drop_table("sync_rows")
    op.drop_table("sync_links")
    op.drop_table("sync_conflicts")
