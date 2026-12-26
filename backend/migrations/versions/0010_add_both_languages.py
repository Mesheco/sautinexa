"""add both languages

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-26 13:50:00
"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("church_styles", schema=None) as batch_op:
        batch_op.add_column(sa.Column("both_languages", sa.Boolean(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("church_styles", schema=None) as batch_op:
        batch_op.drop_column("both_languages")
