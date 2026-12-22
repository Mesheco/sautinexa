"""add bibles and scripture detections

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-22 17:45:42.726774
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bible_translations",
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("licence", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "language IN ('en', 'sw')", name=op.f("ck_bible_translations_language_known")
        ),
        sa.CheckConstraint(
            "length(trim(licence)) > 0", name=op.f("ck_bible_translations_licence_not_blank")
        ),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_bible_translations")),
    )
    op.create_table(
        "bible_verses",
        sa.Column("translation", sa.String(length=16), nullable=False),
        sa.Column("book", sa.Integer(), nullable=False),
        sa.Column("chapter", sa.Integer(), nullable=False),
        sa.Column("verse", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.CheckConstraint("book BETWEEN 1 AND 66", name=op.f("ck_bible_verses_book_known")),
        sa.CheckConstraint(
            "chapter > 0 AND verse > 0", name=op.f("ck_bible_verses_numbers_above_zero")
        ),
        sa.CheckConstraint("length(trim(text)) > 0", name=op.f("ck_bible_verses_text_not_blank")),
        sa.ForeignKeyConstraint(
            ["translation"],
            ["bible_translations.code"],
            name=op.f("fk_bible_verses_translation_bible_translations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "translation", "book", "chapter", "verse", name=op.f("pk_bible_verses")
        ),
    )
    op.create_table(
        "scripture_detections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("service_id", sa.Uuid(), nullable=False),
        sa.Column("segment_id", sa.Uuid(), nullable=True),
        sa.Column("spoken_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("found_by", sa.String(length=16), nullable=False),
        sa.Column("heard", sa.Text(), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=False),
        sa.Column("book", sa.Integer(), nullable=False),
        sa.Column("chapter", sa.Integer(), nullable=False),
        sa.Column("first_verse", sa.Integer(), nullable=True),
        sa.Column("last_verse", sa.Integer(), nullable=True),
        sa.Column("certain", sa.Boolean(), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("alternatives", sa.JSON(), nullable=False),
        sa.Column("first_understood", sa.String(length=80), nullable=False),
        sa.Column("translation", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "found_by IN ('reference', 'quotation', 'operator')",
            name=op.f("ck_scripture_detections_found_by_known"),
        ),
        sa.CheckConstraint(
            "language IN ('en', 'sw')", name=op.f("ck_scripture_detections_language_known")
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name=op.f("ck_scripture_detections_status_known"),
        ),
        sa.CheckConstraint(
            "book BETWEEN 1 AND 66 AND chapter > 0",
            name=op.f("ck_scripture_detections_passage_known"),
        ),
        sa.CheckConstraint(
            "first_verse > 0", name=op.f("ck_scripture_detections_first_verse_above_zero")
        ),
        sa.CheckConstraint(
            "last_verse > first_verse", name=op.f("ck_scripture_detections_verses_in_order")
        ),
        sa.ForeignKeyConstraint(
            ["segment_id"],
            ["transcript_segments.id"],
            name=op.f("fk_scripture_detections_segment_id_transcript_segments"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["service_id"],
            ["services.id"],
            name=op.f("fk_scripture_detections_service_id_services"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["translation"],
            ["bible_translations.code"],
            name=op.f("fk_scripture_detections_translation_bible_translations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scripture_detections")),
    )
    with op.batch_alter_table("scripture_detections", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_scripture_detections_segment_id"), ["segment_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_scripture_detections_service_id"), ["service_id"], unique=False
        )

    # Added directly, not with batch_alter_table. That would rebuild the table of churches, which
    # SQLite refuses when services belong to them.
    op.add_column("churches", sa.Column("english_bible", sa.String(length=16), nullable=True))
    op.add_column("churches", sa.Column("kiswahili_bible", sa.String(length=16), nullable=True))


def downgrade() -> None:
    op.drop_column("churches", "kiswahili_bible")
    op.drop_column("churches", "english_bible")

    with op.batch_alter_table("scripture_detections", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_scripture_detections_service_id"))
        batch_op.drop_index(batch_op.f("ix_scripture_detections_segment_id"))

    op.drop_table("scripture_detections")
    op.drop_table("bible_verses")
    op.drop_table("bible_translations")
