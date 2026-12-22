"""add the language of each transcript line

Until now a line had the language of its whole audio session. Older lines keep that language.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-22 17:20:00
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("transcript_segments") as batch_op:
        batch_op.add_column(sa.Column("language", sa.String(length=8), nullable=True))
        batch_op.add_column(sa.Column("language_confidence", sa.Double(), nullable=True))

    op.execute(
        "UPDATE transcript_segments SET language = (SELECT language FROM audio_sessions "
        "WHERE audio_sessions.id = transcript_segments.audio_session_id)"
    )

    with op.batch_alter_table("transcript_segments") as batch_op:
        batch_op.alter_column("language", existing_type=sa.String(length=8), nullable=False)
        batch_op.create_check_constraint(
            op.f("ck_transcript_segments_language_known"), "language IN ('en', 'sw')"
        )
        batch_op.create_check_constraint(
            op.f("ck_transcript_segments_language_confidence_in_range"),
            "language_confidence BETWEEN 0.5 AND 1",
        )


def downgrade() -> None:
    with op.batch_alter_table("transcript_segments") as batch_op:
        batch_op.drop_constraint(
            op.f("ck_transcript_segments_language_confidence_in_range"), type_="check"
        )
        batch_op.drop_constraint(op.f("ck_transcript_segments_language_known"), type_="check")
        batch_op.drop_column("language_confidence")
        batch_op.drop_column("language")
