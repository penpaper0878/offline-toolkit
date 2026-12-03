"""Running account and final bills on an estimate (EST-005), and the bill that paid each measurement book entry.

A bill's premium, deductions and, once passed, its figures are a JSON document (JSONB on PostgreSQL); its net payable is kept
in paise for lists.

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-21 05:58:10
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bills",
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("estimate_id", sa.Uuid(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=12), nullable=False),
        sa.Column("upto", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False),
        sa.Column("doc", sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"), nullable=False),
        sa.Column("net_paise", sa.BigInteger(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("prepared_by_name", sa.String(length=200), nullable=False),
        sa.Column("passed_by_name", sa.String(length=200), nullable=False),
        sa.Column("passed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name=op.f("fk_bills_created_by_users"), ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["estimate_id"], ["estimates.id"], name=op.f("fk_bills_estimate_id_estimates"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], name=op.f("fk_bills_org_id_organizations"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bills")),
        sa.UniqueConstraint("estimate_id", "number", name=op.f("uq_bills_estimate_id")),
    )
    with op.batch_alter_table("bills", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_bills_estimate_id"), ["estimate_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_bills_org_id"), ["org_id"], unique=False)
    with op.batch_alter_table("mb_entries", schema=None) as batch_op:
        batch_op.add_column(sa.Column("bill_id", sa.Uuid(), nullable=True))
        batch_op.create_index(batch_op.f("ix_mb_entries_bill_id"), ["bill_id"], unique=False)
        batch_op.create_foreign_key(batch_op.f("fk_mb_entries_bill_id_bills"), "bills", ["bill_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    with op.batch_alter_table("mb_entries", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("fk_mb_entries_bill_id_bills"), type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_mb_entries_bill_id"))
        batch_op.drop_column("bill_id")
    with op.batch_alter_table("bills", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_bills_org_id"))
        batch_op.drop_index(batch_op.f("ix_bills_estimate_id"))
    op.drop_table("bills")
