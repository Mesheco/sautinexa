"""add projection

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-22 19:00:20.038236
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "church_images",
        sa.Column("church_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("media_type", sa.String(length=32), nullable=False),
        sa.Column("version", sa.String(length=16), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('logo', 'background')", name=op.f("ck_church_images_kind_known")
        ),
        sa.ForeignKeyConstraint(
            ["church_id"],
            ["churches.id"],
            name=op.f("fk_church_images_church_id_churches"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("church_id", "kind", name=op.f("pk_church_images")),
    )
    op.create_table(
        "church_styles",
        sa.Column("church_id", sa.Uuid(), nullable=False),
        sa.Column("theme", sa.String(length=16), nullable=False),
        sa.Column("font", sa.String(length=16), nullable=False),
        sa.Column("text_size", sa.String(length=16), nullable=False),
        sa.CheckConstraint(
            "font IN ('clean', 'classic', 'round')", name=op.f("ck_church_styles_font_known")
        ),
        sa.CheckConstraint(
            "text_size IN ('medium', 'large', 'extra')",
            name=op.f("ck_church_styles_text_size_known"),
        ),
        sa.CheckConstraint(
            "theme IN ('night', 'blue', 'green', 'wine', 'paper', 'picture')",
            name=op.f("ck_church_styles_theme_known"),
        ),
        sa.ForeignKeyConstraint(
            ["church_id"],
            ["churches.id"],
            name=op.f("fk_church_styles_church_id_churches"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("church_id", name=op.f("pk_church_styles")),
    )
    op.create_table(
        "projected_slides",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("service_id", sa.Uuid(), nullable=False),
        sa.Column("detection_id", sa.Uuid(), nullable=True),
        sa.Column("translation", sa.String(length=16), nullable=False),
        sa.Column("book", sa.Integer(), nullable=False),
        sa.Column("chapter", sa.Integer(), nullable=False),
        sa.Column("first_verse", sa.Integer(), nullable=False),
        sa.Column("last_verse", sa.Integer(), nullable=True),
        sa.Column("shown_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "book BETWEEN 1 AND 66 AND chapter > 0", name=op.f("ck_projected_slides_passage_known")
        ),
        sa.CheckConstraint(
            "first_verse > 0", name=op.f("ck_projected_slides_first_verse_above_zero")
        ),
        sa.CheckConstraint(
            "last_verse > first_verse", name=op.f("ck_projected_slides_verses_in_order")
        ),
        sa.ForeignKeyConstraint(
            ["detection_id"],
            ["scripture_detections.id"],
            name=op.f("fk_projected_slides_detection_id_scripture_detections"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["service_id"],
            ["services.id"],
            name=op.f("fk_projected_slides_service_id_services"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["translation"],
            ["bible_translations.code"],
            name=op.f("fk_projected_slides_translation_bible_translations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_projected_slides")),
    )
    with op.batch_alter_table("projected_slides", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_projected_slides_detection_id"), ["detection_id"], unique=False
        )
        batch_op.create_index(
            batch_op.f("ix_projected_slides_service_id"), ["service_id"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("projected_slides", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_projected_slides_service_id"))
        batch_op.drop_index(batch_op.f("ix_projected_slides_detection_id"))

    op.drop_table("projected_slides")
    op.drop_table("church_styles")
    op.drop_table("church_images")
