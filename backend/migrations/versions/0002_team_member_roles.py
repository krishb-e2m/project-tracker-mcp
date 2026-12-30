"""add team member roles and active status

Revision ID: 0002_team_member_roles
Revises: 0001_initial_schema
Create Date: 2026-12-30 10:45:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_team_member_roles"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "team_members",
        sa.Column("role", sa.Text(), server_default="member", nullable=False),
    )
    op.add_column(
        "team_members",
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
    )
    op.create_check_constraint(
        "ck_team_members_role",
        "team_members",
        "role IN ('admin', 'member')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_team_members_role", "team_members", type_="check")
    op.drop_column("team_members", "is_active")
    op.drop_column("team_members", "role")
