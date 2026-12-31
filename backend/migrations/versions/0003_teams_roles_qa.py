"""add teams, hierarchy roles, and qa task status

Revision ID: 0003_teams_roles_qa
Revises: 0002_team_member_roles
Create Date: 2026-12-31 11:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_teams_roles_qa"
down_revision: Union[str, None] = "0002_team_member_roles"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

LEGACY_MEMBER_ASSIGNMENTS = [
    ("aarav@e2m.example", "ai_engineer", "Team Alpha"),
    ("priya@e2m.example", "associate_ai_engineer", "Team Alpha"),
    ("rohan@e2m.example", "ai_intern", "Team Alpha"),
    ("sneha@e2m.example", "ai_engineer", "Team Beta"),
    ("vikram@e2m.example", "associate_ai_engineer", "Team Beta"),
]


def _get_or_create_team(conn: sa.Connection, name: str) -> int:
    team_id = conn.execute(
        sa.text("SELECT id FROM teams WHERE lower(name) = lower(:name)"),
        {"name": name},
    ).scalar()
    if team_id is None:
        team_id = conn.execute(
            sa.text("INSERT INTO teams (name) VALUES (:name) RETURNING id"),
            {"name": name},
        ).scalar_one()
    return team_id


def upgrade() -> None:
    op.create_table(
        "teams",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("uq_teams_name_lower", "teams", [sa.text("lower(name)")], unique=True)

    op.add_column(
        "team_members",
        sa.Column(
            "team_id",
            sa.Integer(),
            sa.ForeignKey("teams.id", ondelete="RESTRICT"),
            nullable=True,
        ),
    )

    op.drop_constraint("ck_team_members_role", "team_members", type_="check")

    conn = op.get_bind()
    team_ids = {
        "Team Alpha": _get_or_create_team(conn, "Team Alpha"),
        "Team Beta": _get_or_create_team(conn, "Team Beta"),
    }

    for email, role, team_name in LEGACY_MEMBER_ASSIGNMENTS:
        conn.execute(
            sa.text(
                """
                UPDATE team_members
                SET role = :role, team_id = :team_id
                WHERE lower(email) = lower(:email)
                  AND role = 'member'
                """
            ),
            {"role": role, "team_id": team_ids[team_name], "email": email},
        )

    # Preserve any other legacy 'member' rows without losing data.
    conn.execute(
        sa.text(
            """
            UPDATE team_members
            SET role = 'ai_intern', team_id = :team_id
            WHERE role = 'member'
            """
        ),
        {"team_id": team_ids["Team Alpha"]},
    )

    # Admin accounts must not belong to a team.
    conn.execute(
        sa.text("UPDATE team_members SET team_id = NULL WHERE role = 'admin'")
    )

    op.alter_column(
        "team_members",
        "role",
        existing_type=sa.Text(),
        server_default="ai_intern",
        existing_nullable=False,
    )
    op.create_check_constraint(
        "ck_team_members_role",
        "team_members",
        "role IN ('admin', 'ai_engineer', 'associate_ai_engineer', 'ai_intern')",
    )
    op.create_check_constraint(
        "ck_team_members_role_team",
        "team_members",
        "(role = 'admin' AND team_id IS NULL) OR (role <> 'admin' AND team_id IS NOT NULL)",
    )

    op.drop_constraint("ck_tasks_status", "tasks", type_="check")
    op.create_check_constraint(
        "ck_tasks_status",
        "tasks",
        "status IN ('todo', 'in_progress', 'qa', 'done')",
    )


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(sa.text("UPDATE tasks SET status = 'in_progress' WHERE status = 'qa'"))
    op.drop_constraint("ck_tasks_status", "tasks", type_="check")
    op.create_check_constraint(
        "ck_tasks_status",
        "tasks",
        "status IN ('todo', 'in_progress', 'done')",
    )

    op.drop_constraint("ck_team_members_role_team", "team_members", type_="check")
    op.drop_constraint("ck_team_members_role", "team_members", type_="check")
    conn.execute(sa.text("UPDATE team_members SET role = 'member' WHERE role <> 'admin'"))
    op.alter_column(
        "team_members",
        "role",
        existing_type=sa.Text(),
        server_default="member",
        existing_nullable=False,
    )
    op.create_check_constraint(
        "ck_team_members_role",
        "team_members",
        "role IN ('admin', 'member')",
    )

    op.drop_column("team_members", "team_id")
    op.drop_index("uq_teams_name_lower", table_name="teams")
    op.drop_table("teams")
