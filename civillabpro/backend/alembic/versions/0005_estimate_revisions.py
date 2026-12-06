"""Issued revisions of an estimate, each recorded as it was issued (EST-008).

The document and the figures worked out from it are JSON documents (JSONB on PostgreSQL). Estimates issued before this
revision have no record of their earlier revisions; their current one is recorded when it is next revised.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-03 19:20:00
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "estimate_revisions",
        sa.Column("estimate_id", sa.Uuid(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("doc", JSON, nullable=False),
        sa.Column("result", JSON, nullable=False),
        sa.Column("total_paise", sa.BigInteger(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("prepared_by_name", sa.String(length=200), nullable=False),
        sa.Column("issued_by_name", sa.String(length=200), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["estimate_id"], ["estimates.id"], name=op.f("fk_estimate_revisions_estimate_id_estimates"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_estimate_revisions")),
        sa.UniqueConstraint("estimate_id", "revision", name=op.f("uq_estimate_revisions_estimate_id")),
    )
    with op.batch_alter_table("estimate_revisions", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_estimate_revisions_estimate_id"), ["estimate_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("estimate_revisions", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_estimate_revisions_estimate_id"))
    op.drop_table("estimate_revisions")
