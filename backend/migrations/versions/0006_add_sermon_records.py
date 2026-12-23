"""add sermon records

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-23 04:56:04.489711
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sermon_records",
        sa.Column("service_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("preacher", sa.String(length=120), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("topics", sa.JSON(), nullable=False),
        sa.Column("key_points", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["service_id"],
            ["services.id"],
            name=op.f("fk_sermon_records_service_id_services"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("service_id", name=op.f("pk_sermon_records")),
    )


def downgrade() -> None:
    op.drop_table("sermon_records")
