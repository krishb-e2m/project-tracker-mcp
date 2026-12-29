from sqlalchemy import Index, Integer, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class TeamMember(Base):
    """Account manager or team member who can log in and own tasks."""

    __tablename__ = "team_members"
    __table_args__ = (Index("uq_team_members_email_lower", text("lower(email)"), unique=True),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)

    tasks = relationship("Task", back_populates="owner")
