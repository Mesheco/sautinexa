"""add pastors desk

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-28 16:20:00
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def allow_roles(roles: str) -> None:
    """SQLite cannot change a rule of a table, so the table is copied into a new one."""
    checked = sa.Table(
        "memberships",
        sa.MetaData(),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("church_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.CheckConstraint(f"role IN ({roles})", name=op.f("ck_memberships_role_known")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_memberships_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "church_id", name=op.f("pk_memberships")),
    )
    with op.batch_alter_table("memberships", copy_from=checked, recreate="always"):
        pass


def upgrade() -> None:
    allow_roles("'admin', 'pastor', 'operator'")
    op.create_table(
        "sermon_drafts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("church_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("preach_on", sa.Date(), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("passages", sa.JSON(), nullable=False),
        sa.Column("points", sa.JSON(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("application", sa.Text(), nullable=False),
        sa.Column("prayer", sa.Text(), nullable=False),
        sa.Column("private_notes", sa.Text(), nullable=False),
        sa.Column("saves", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_sermon_drafts_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sermon_drafts")),
    )
    with op.batch_alter_table("sermon_drafts", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_sermon_drafts_user_id"), ["user_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("sermon_drafts", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_sermon_drafts_user_id"))
    op.drop_table("sermon_drafts")
    # An older SautiNexa does not know pastors. They could do at least what an operator may do.
    op.execute("UPDATE memberships SET role = 'operator' WHERE role = 'pastor'")
    allow_roles("'admin', 'operator'")
