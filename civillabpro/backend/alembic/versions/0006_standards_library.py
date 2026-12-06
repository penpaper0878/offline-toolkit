"""Standards library (STD-001 to STD-003): the organisation's register of standards, its clause entries, its notes on clauses and
each user's bookmarks.

Amendments are a JSON list on the standard (JSONB on PostgreSQL). The clauses the engines cite are not stored: they come with the
installed engines.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-06 09:00:00
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table("standards",
    sa.Column("org_id", sa.Uuid(), nullable=False),
    sa.Column("designation", sa.String(length=60), nullable=False),
    sa.Column("year", sa.Integer(), nullable=True),
    sa.Column("title", sa.String(length=300), nullable=False),
    sa.Column("kind", sa.String(length=30), nullable=False),
    sa.Column("body", sa.String(length=120), nullable=False),
    sa.Column("committee", sa.String(length=40), nullable=False),
    sa.Column("status", sa.String(length=20), nullable=False),
    sa.Column("reaffirmed", sa.Integer(), nullable=True),
    sa.Column("superseded_by", sa.String(length=80), nullable=False),
    sa.Column("amendments", JSON, nullable=False),
    sa.Column("checked_on", sa.Date(), nullable=True),
    sa.Column("notes", sa.Text(), nullable=False),
    sa.Column("used_for", sa.Text(), nullable=False),
    sa.Column("built_in", sa.Boolean(), nullable=False),
    sa.Column("created_by", sa.Uuid(), nullable=True),
    sa.Column("id", sa.Uuid(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(["created_by"], ["users.id"], name=op.f("fk_standards_created_by_users"), ondelete="SET NULL"),
    sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], name=op.f("fk_standards_org_id_organizations"), ondelete="CASCADE"),
    sa.PrimaryKeyConstraint("id", name=op.f("pk_standards")),
    sa.UniqueConstraint("org_id", "designation", "year", name=op.f("uq_standards_org_id"))
    )
    with op.batch_alter_table("standards", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_standards_org_id"), ["org_id"], unique=False)

    op.create_table("standard_bookmarks",
    sa.Column("user_id", sa.Uuid(), nullable=False),
    sa.Column("standard_id", sa.Uuid(), nullable=False),
    sa.Column("clause", sa.String(length=40), nullable=False),
    sa.Column("note", sa.String(length=300), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("id", sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(["standard_id"], ["standards.id"], name=op.f("fk_standard_bookmarks_standard_id_standards"), ondelete="CASCADE"),
    sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_standard_bookmarks_user_id_users"), ondelete="CASCADE"),
    sa.PrimaryKeyConstraint("id", name=op.f("pk_standard_bookmarks")),
    sa.UniqueConstraint("user_id", "standard_id", "clause", name=op.f("uq_standard_bookmarks_user_id"))
    )
    with op.batch_alter_table("standard_bookmarks", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_standard_bookmarks_standard_id"), ["standard_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_standard_bookmarks_user_id"), ["user_id"], unique=False)

    op.create_table("standard_clauses",
    sa.Column("standard_id", sa.Uuid(), nullable=False),
    sa.Column("clause", sa.String(length=40), nullable=False),
    sa.Column("title", sa.String(length=300), nullable=False),
    sa.Column("summary", sa.Text(), nullable=False),
    sa.Column("updated_by_name", sa.String(length=200), nullable=False),
    sa.Column("id", sa.Uuid(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(["standard_id"], ["standards.id"], name=op.f("fk_standard_clauses_standard_id_standards"), ondelete="CASCADE"),
    sa.PrimaryKeyConstraint("id", name=op.f("pk_standard_clauses")),
    sa.UniqueConstraint("standard_id", "clause", name=op.f("uq_standard_clauses_standard_id"))
    )
    with op.batch_alter_table("standard_clauses", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_standard_clauses_standard_id"), ["standard_id"], unique=False)

    op.create_table("standard_notes",
    sa.Column("standard_id", sa.Uuid(), nullable=False),
    sa.Column("clause", sa.String(length=40), nullable=False),
    sa.Column("body", sa.Text(), nullable=False),
    sa.Column("author_id", sa.Uuid(), nullable=True),
    sa.Column("author_name", sa.String(length=200), nullable=False),
    sa.Column("id", sa.Uuid(), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(["author_id"], ["users.id"], name=op.f("fk_standard_notes_author_id_users"), ondelete="SET NULL"),
    sa.ForeignKeyConstraint(["standard_id"], ["standards.id"], name=op.f("fk_standard_notes_standard_id_standards"), ondelete="CASCADE"),
    sa.PrimaryKeyConstraint("id", name=op.f("pk_standard_notes"))
    )
    with op.batch_alter_table("standard_notes", schema=None) as batch_op:
        batch_op.create_index("ix_standard_notes_standard_clause", ["standard_id", "clause"], unique=False)



def downgrade() -> None:
    with op.batch_alter_table("standard_notes", schema=None) as batch_op:
        batch_op.drop_index("ix_standard_notes_standard_clause")

    op.drop_table("standard_notes")
    with op.batch_alter_table("standard_clauses", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_standard_clauses_standard_id"))

    op.drop_table("standard_clauses")
    with op.batch_alter_table("standard_bookmarks", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_standard_bookmarks_user_id"))
        batch_op.drop_index(batch_op.f("ix_standard_bookmarks_standard_id"))

    op.drop_table("standard_bookmarks")
    with op.batch_alter_table("standards", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_standards_org_id"))

    op.drop_table("standards")
