"""add pilot results and corrected lines

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-23 08:12:36.759404
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "voice_tests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("church_id", sa.Uuid(), nullable=False),
        sa.Column("made_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("app_version", sa.String(length=20), nullable=False),
        sa.Column("reading", sa.String(length=16), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("model", sa.String(length=80), nullable=False),
        sa.Column("microphone", sa.String(length=200), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("mistakes", sa.Integer(), nullable=False),
        sa.Column("wrong_passages", sa.Integer(), nullable=False),
        sa.Column("typical_delay_ms", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["church_id"],
            ["churches.id"],
            name=op.f("fk_voice_tests_church_id_churches"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_voice_tests")),
    )
    with op.batch_alter_table("voice_tests", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_voice_tests_church_id"), ["church_id"], unique=False)

    op.create_table(
        "service_checks",
        sa.Column("service_id", sa.Uuid(), nullable=False),
        sa.Column("missed", sa.Integer(), nullable=True),
        sa.Column("wrong_on_screen", sa.Integer(), nullable=True),
        sa.CheckConstraint("missed >= 0", name=op.f("ck_service_checks_missed_not_negative")),
        sa.CheckConstraint(
            "wrong_on_screen >= 0", name=op.f("ck_service_checks_wrong_not_negative")
        ),
        sa.ForeignKeyConstraint(
            ["service_id"],
            ["services.id"],
            name=op.f("fk_service_checks_service_id_services"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("service_id", name=op.f("pk_service_checks")),
    )
    op.create_table(
        "listening_measurements",
        sa.Column("audio_session_id", sa.Uuid(), nullable=False),
        sa.Column("app_version", sa.String(length=20), nullable=False),
        sa.Column("audio_seconds", sa.Double(), nullable=False),
        sa.Column("delays_ms", sa.JSON(), nullable=False),
        sa.Column("cpu_percent", sa.Double(), nullable=False),
        sa.Column("memory_mb", sa.Integer(), nullable=False),
        sa.Column("cores", sa.Integer(), nullable=False),
        sa.Column("computer_memory_mb", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["audio_session_id"],
            ["audio_sessions.id"],
            name=op.f("fk_listening_measurements_audio_session_id_audio_sessions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("audio_session_id", name=op.f("pk_listening_measurements")),
    )
    with op.batch_alter_table("transcript_segments", schema=None) as batch_op:
        batch_op.add_column(sa.Column("heard", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("transcript_segments", schema=None) as batch_op:
        batch_op.drop_column("heard")

    op.drop_table("listening_measurements")
    op.drop_table("service_checks")
    with op.batch_alter_table("voice_tests", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_voice_tests_church_id"))

    op.drop_table("voice_tests")
