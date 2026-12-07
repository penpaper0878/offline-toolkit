"""Per-project membership (IDN-010): a project may be restricted to its members; audit entries name their project.

The project of each existing audit entry is filled in from what it records: a project's own entries, and those of its designs
and estimates (measurement book and bill entries are recorded against their estimate). An entry whose design or estimate has
since been deleted keeps no project and stays readable by everyone who reads the audit trail, as it was.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-07 18:00:00
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("projects", schema=None) as batch_op:
        # A constant default: SQLite adds the column in place. An expression (sa.false()) would make the batch rebuild the table.
        batch_op.add_column(sa.Column("restricted", sa.Boolean(), nullable=False, server_default="0"))

    op.create_table(
        "project_members",
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("added_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], name=op.f("fk_project_members_project_id_projects"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_project_members_user_id_users"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["added_by"], ["users.id"], name=op.f("fk_project_members_added_by_users"), ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("project_id", "user_id", name=op.f("pk_project_members")),
    )
    with op.batch_alter_table("project_members", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_project_members_user_id"), ["user_id"], unique=False)

    with op.batch_alter_table("audit_log", schema=None) as batch_op:
        batch_op.add_column(sa.Column("project_id", sa.Uuid(), nullable=True))
        batch_op.create_index(batch_op.f("ix_audit_log_project_id"), ["project_id"], unique=False)

    op.execute("UPDATE audit_log SET project_id = entity_id WHERE entity_type = 'project'")
    op.execute("UPDATE audit_log SET project_id = (SELECT d.project_id FROM structural_designs d WHERE d.id = audit_log.entity_id) "
               "WHERE entity_type = 'structural_design'")
    op.execute("UPDATE audit_log SET project_id = (SELECT e.project_id FROM estimates e WHERE e.id = audit_log.entity_id) "
               "WHERE entity_type = 'estimate'")


def downgrade() -> None:
    with op.batch_alter_table("audit_log", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_audit_log_project_id"))
        batch_op.drop_column("project_id")
    with op.batch_alter_table("project_members", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_project_members_user_id"))
    op.drop_table("project_members")
    with op.batch_alter_table("projects", schema=None) as batch_op:
        batch_op.drop_column("restricted")
