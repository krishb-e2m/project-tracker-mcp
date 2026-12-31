from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import bcrypt
import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.models import Client, Project, Task, Team, TeamMember
from seed.load_seed import seed_data

IST = ZoneInfo("Asia/Kolkata")


def test_client_name_unique_case_insensitive(db_session) -> None:
    seed_data(db_session)
    db_session.add(Client(name="brightside studio"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_project_name_unique_per_client_case_insensitive(db_session) -> None:
    seed_data(db_session)
    brightside = db_session.scalar(
        select(Client).where(func.lower(Client.name) == "brightside studio")
    )
    harbor = db_session.scalar(select(Client).where(func.lower(Client.name) == "harbor health"))
    assert brightside is not None and harbor is not None

    # Same name under a different client is allowed
    db_session.add(Project(client_id=harbor.id, name="Website Redesign"))
    db_session.flush()

    # Duplicate case-insensitive name under the same client fails
    db_session.add(Project(client_id=brightside.id, name="website redesign"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_team_member_email_unique_case_insensitive(db_session) -> None:
    seed_data(db_session)
    team_id = db_session.scalar(select(Team.id).limit(1))
    assert team_id is not None
    db_session.add(
        TeamMember(
            name="Duplicate",
            email="AARAV@E2M.EXAMPLE",
            password_hash="hashed",
            role="ai_intern",
            team_id=team_id,
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_task_title_unique_per_project_case_insensitive(db_session) -> None:
    seed_data(db_session)
    project = db_session.scalar(select(Project).limit(1))
    assert project is not None

    db_session.add(
        Task(
            project_id=project.id,
            title="Unique Check Task",
            status="todo",
            due_date=date.today(),
        )
    )
    db_session.flush()

    db_session.add(
        Task(
            project_id=project.id,
            title="unique check task",
            status="todo",
            due_date=date.today(),
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_task_status_check_constraint(db_session) -> None:
    seed_data(db_session)
    project = db_session.scalar(select(Project).limit(1))
    assert project is not None

    db_session.add(
        Task(
            project_id=project.id,
            title="Invalid Status Task",
            status="blocked",
            due_date=date.today() + timedelta(days=1),
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_task_due_date_required(db_session) -> None:
    seed_data(db_session)
    project = db_session.scalar(select(Project).limit(1))
    assert project is not None

    db_session.add(
        Task(
            project_id=project.id,
            title="Missing Due Date Task",
            status="todo",
            due_date=None,  # type: ignore[arg-type]
        )
    )
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_seed_counts_and_idempotency(db_session) -> None:
    first_counts = seed_data(db_session)
    second_counts = seed_data(db_session)

    assert first_counts == {
        "teams": 2,
        "team_members": 7,
        "clients": 5,
        "projects": 12,
        "tasks": 60,
    }
    assert second_counts == first_counts

    today_ist = datetime.now(IST).date()
    overdue_count = db_session.scalar(
        select(func.count(Task.id)).where(Task.due_date < today_ist, Task.status != "done")
    )
    unassigned_count = db_session.scalar(
        select(func.count(Task.id)).where(Task.owner_id.is_(None))
    )
    assert overdue_count == 15
    assert unassigned_count == 8

    brightside_homepage = db_session.scalar(
        select(Task)
        .join(Project, Task.project_id == Project.id)
        .join(Client, Project.client_id == Client.id)
        .where(
            func.lower(Client.name) == "brightside studio",
            func.lower(Task.title).contains("homepage"),
        )
    )
    assert brightside_homepage is not None

    member = db_session.scalar(select(TeamMember).limit(1))
    assert member is not None
    expected_pw = get_settings().seed_demo_password.encode("utf-8")
    assert member.password_hash != get_settings().seed_demo_password
    assert bcrypt.checkpw(expected_pw, member.password_hash.encode("utf-8"))
    members = db_session.scalars(select(TeamMember)).all()
    demo_members = [member for member in members if member.email != "admin@e2m.example"]
    assert len(demo_members) == 6
    assert all(
        member.role in {"ai_engineer", "associate_ai_engineer", "ai_intern"}
        and member.team_id is not None
        and member.is_active
        for member in demo_members
    )
    admin = db_session.scalar(
        select(TeamMember).where(func.lower(TeamMember.email) == "admin@e2m.example")
    )
    assert admin is not None
    assert admin.role == "admin" and admin.team_id is None and admin.is_active
    assert bcrypt.checkpw(
        get_settings().seed_admin_password.encode("utf-8"),
        admin.password_hash.encode("utf-8"),
    )


def test_reseed_preserves_modified_task_status_and_due_date(db_session) -> None:
    seed_data(db_session)
    task = db_session.scalar(
        select(Task).where(func.lower(Task.title) == "update homepage hero and pricing")
    )
    assert task is not None

    original_status = task.status
    original_due_date = task.due_date
    new_due_date = original_due_date + timedelta(days=10)
    task.status = "done"
    task.due_date = new_due_date
    db_session.commit()

    # Re-running seed must not overwrite existing task's status or due_date
    seed_data(db_session)
    db_session.refresh(task)
    assert task.status == "done"
    assert task.due_date == new_due_date

    # Restore original values so repeated test runs start from clean seeded state
    task.status = original_status
    task.due_date = original_due_date
    db_session.commit()
