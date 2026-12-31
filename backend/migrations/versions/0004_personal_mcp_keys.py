"""add personal mcp_keys table

Revision ID: 0004_personal_mcp_keys
Revises: 0003_teams_roles_qa
Create Date: 2026-12-31 12:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_personal_mcp_keys"
down_revision: Union[str, None] = "0003_teams_roles_qa"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "mcp_keys",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("team_members.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("key_prefix", sa.Text(), nullable=False),
        sa.Column("key_hash", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("uq_mcp_keys_key_hash", "mcp_keys", ["key_hash"], unique=True)
    op.create_index(
        "uq_mcp_keys_user_active",
        "mcp_keys",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("revoked_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_mcp_keys_user_active", table_name="mcp_keys")
    op.drop_index("uq_mcp_keys_key_hash", table_name="mcp_keys")
    op.drop_table("mcp_keys")
