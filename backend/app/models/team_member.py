from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class TeamMember(Base):
    """Account manager or team member who can log in and own tasks."""

    __tablename__ = "team_members"
    __table_args__ = (
        CheckConstraint(
            "role IN ('admin', 'ai_engineer', 'associate_ai_engineer', 'ai_intern')",
            name="ck_team_members_role",
        ),
        CheckConstraint(
            "(role = 'admin' AND team_id IS NULL) OR (role <> 'admin' AND team_id IS NOT NULL)",
            name="ck_team_members_role_team",
        ),
        Index("uq_team_members_email_lower", text("lower(email)"), unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="ai_intern",
        server_default="ai_intern",
    )
    team_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("teams.id", ondelete="RESTRICT"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    team = relationship("Team", back_populates="members")
    tasks = relationship("Task", back_populates="owner")
