"""A superseded revision of a design keeps who approved it and when (UI-011).

Revisions superseded before this one recorded only that they were approved. Their checker is taken from the audit log's
"design.approved" entry for that design and revision, the latest where there are several; where there is none the name stays
empty and the history says it was not recorded.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-07 10:00:00
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("structural_design_revisions", schema=None) as batch_op:
        batch_op.add_column(sa.Column("approved_by_name", sa.String(length=200), nullable=False, server_default=""))
        batch_op.add_column(sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))
    conn = op.get_bind()
    approved = conn.execute(sa.text("SELECT id, design_id, revision FROM structural_design_revisions WHERE review_status = 'approved'")).fetchall()
    for row_id, design_id, rev in approved:
        hit = conn.execute(sa.text(
            "SELECT user_name, created_at FROM audit_log WHERE action = 'design.approved' AND entity_id = :design AND summary LIKE :tail "
            "ORDER BY created_at DESC LIMIT 1"), {"design": design_id, "tail": f"% R{rev} approved"}).first()
        if hit is not None:
            conn.execute(sa.text("UPDATE structural_design_revisions SET approved_by_name = :name, approved_at = :at WHERE id = :id"),
                         {"name": hit[0] or "", "at": hit[1], "id": row_id})


def downgrade() -> None:
    with op.batch_alter_table("structural_design_revisions", schema=None) as batch_op:
        batch_op.drop_column("approved_at")
        batch_op.drop_column("approved_by_name")
