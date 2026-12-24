"""Custom roles (IDN-011): an organisation's own roles, named sets of the permissions, given to users beside the system roles.

A user who holds one has role "custom" and the role in ``custom_role_id``. The key is not cascaded or set null: a role held by
anyone is not deleted (the service refuses), and an organisation's deletion removes its users and roles in one statement.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-24 09:00:00
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "roles",
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("description", sa.String(length=300), nullable=False),
        sa.Column("permissions", sa.JSON().with_variant(postgresql.JSONB(), "postgresql"), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["org_id"], ["organizations.id"], name=op.f("fk_roles_org_id_organizations"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roles")),
        sa.UniqueConstraint("org_id", "name", name=op.f("uq_roles_org_id"))
    )
    with op.batch_alter_table("roles", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_roles_org_id"), ["org_id"], unique=False)

    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.add_column(sa.Column("custom_role_id", sa.Uuid(), nullable=True))
        batch_op.create_index(batch_op.f("ix_users_custom_role_id"), ["custom_role_id"], unique=False)
        batch_op.create_foreign_key(batch_op.f("fk_users_custom_role_id_roles"), "roles", ["custom_role_id"], ["id"])


def downgrade() -> None:
    # A user who held a custom role goes back to the viewer's, the least a system role allows: their role is gone with the table.
    op.execute("UPDATE users SET role = 'viewer' WHERE role = 'custom'")
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f("fk_users_custom_role_id_roles"), type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_users_custom_role_id"))
        batch_op.drop_column("custom_role_id")

    with op.batch_alter_table("roles", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_roles_org_id"))

    op.drop_table("roles")
