from datetime import date, timedelta
from urllib.parse import urlparse, urlunparse
from uuid import uuid4

import bcrypt
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.config import get_settings
from app.main import app
from app.models import Client, Project, Task, Team, TeamMember
from app.services import tracker_service
from app.services.auth_service import issue_personal_mcp_key
from seed.load_seed import seed_data
from tests.conftest import get_safe_test_database_url

ACTORS = (
    "admin",
    "ai_engineer",
    "associate_ai_engineer",
    "ai_intern",
    "api_key",
    "anonymous",
)


@pytest.fixture()
def role_client(db_session):
    seed_data(db_session)

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def _login_header(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture()
def credentials(role_client, db_session):
    settings = get_settings()
    demo_pw = settings.seed_demo_password
    admin_member = _member_by_email(db_session, "admin@e2m.example")
    admin_key, _ = issue_personal_mcp_key(db_session, admin_member.id)
    return {
        "admin": _login_header(role_client, "admin@e2m.example", settings.seed_admin_password),
        "ai_engineer": _login_header(role_client, "aarav@e2m.example", demo_pw),
        "associate_ai_engineer": _login_header(role_client, "priya@e2m.example", demo_pw),
        "ai_intern": _login_header(role_client, "rohan@e2m.example", demo_pw),
        "beta_engineer": _login_header(role_client, "sneha@e2m.example", demo_pw),
        "beta_associate": _login_header(role_client, "vikram@e2m.example", demo_pw),
        "beta_intern": _login_header(role_client, "meera@e2m.example", demo_pw),
        "api_key": {"Authorization": f"Bearer {admin_key}"},
        "anonymous": {},
    }


def _unique(prefix: str) -> str:
    return f"{prefix} {uuid4().hex}"


def _create_task(
    db: Session,
    project_id: int,
    owner_email: str | None,
    *,
    status: str = "todo",
    due_date: date = date(2027, 1, 15),
) -> Task:
    owner_id = None
    if owner_email is not None:
        owner_id = db.scalar(
            select(TeamMember.id).where(func.lower(TeamMember.email) == owner_email.lower())
        )
        assert owner_id is not None
    task = Task(
        project_id=project_id,
        owner_id=owner_id,
        title=_unique("role test task"),
        status=status,
        due_date=due_date,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def _member_by_email(db: Session, email: str) -> TeamMember:
    member = db.scalar(select(TeamMember).where(func.lower(TeamMember.email) == email.lower()))
    assert member is not None
    return member


def test_read_permissions_by_role(role_client, credentials) -> None:
    expected = {
        "/clients": {
            "admin": 200,
            "ai_engineer": 403,
            "associate_ai_engineer": 403,
            "ai_intern": 403,
            "api_key": 200,
            "anonymous": 401,
        },
        "/projects": {
            "admin": 200,
            "ai_engineer": 403,
            "associate_ai_engineer": 403,
            "ai_intern": 403,
            "api_key": 200,
            "anonymous": 401,
        },
        "/tasks": {
            "admin": 200,
            "ai_engineer": 200,
            "associate_ai_engineer": 200,
            "ai_intern": 200,
            "api_key": 200,
            "anonymous": 401,
        },
        "/teams": {
            "admin": 200,
            "ai_engineer": 403,
            "associate_ai_engineer": 403,
            "ai_intern": 403,
            "api_key": 200,
            "anonymous": 401,
        },
        "/team-members": {
            "admin": 200,
            "ai_engineer": 403,
            "associate_ai_engineer": 403,
            "ai_intern": 403,
            "api_key": 200,
            "anonymous": 401,
        },
        "/auth/me": {
            "admin": 200,
            "ai_engineer": 200,
            "associate_ai_engineer": 200,
            "ai_intern": 200,
            "api_key": 200,
            "anonymous": 401,
        },
    }
    for path, role_results in expected.items():
        for actor, status_code in role_results.items():
            response = role_client.get(path, headers=credentials[actor])
            assert response.status_code == status_code, (path, actor, response.text)

    teams = role_client.get("/teams", headers=credentials["admin"]).json()
    assert [t["name"] for t in teams] == ["Team Alpha", "Team Beta"]

    members = role_client.get("/team-members", headers=credentials["admin"]).json()
    assert len(members) == 7
    assert all("password_hash" not in member for member in members)


def test_visibility_and_counts_by_role_and_team(role_client, credentials, db_session) -> None:
    admin_tasks = role_client.get("/tasks?limit=200", headers=credentials["admin"]).json()
    assert admin_tasks["total"] == 60
    assert any(t["owner"] is None for t in admin_tasks["items"])

    # Admin team filter
    alpha_only = role_client.get(
        "/tasks?team=Team%20Alpha&limit=200", headers=credentials["admin"]
    ).json()
    assert alpha_only["total"] > 0
    assert all(t["team"] == "Team Alpha" for t in alpha_only["items"])

    bad_team = role_client.get("/tasks?team=No%20Such%20Team", headers=credentials["admin"])
    assert bad_team.status_code == 400
    assert "Team Alpha" in bad_team.json()["detail"]

    # AI engineer (Team Alpha) sees Aarav, Priya, Rohan only
    eng_tasks = role_client.get("/tasks?limit=200", headers=credentials["ai_engineer"]).json()
    eng_owners = {t["owner"] for t in eng_tasks["items"]}
    assert eng_owners == {"Aarav Mehta", "Priya Nair", "Rohan Kapoor"}
    assert sum(eng_tasks["counts_per_client"].values()) == eng_tasks["total"]

    # Associate (Team Alpha) sees Priya, Rohan only
    assoc_tasks = role_client.get(
        "/tasks?limit=200", headers=credentials["associate_ai_engineer"]
    ).json()
    assoc_owners = {t["owner"] for t in assoc_tasks["items"]}
    assert assoc_owners == {"Priya Nair", "Rohan Kapoor"}
    assert sum(assoc_tasks["counts_per_client"].values()) == assoc_tasks["total"]

    # Intern (Team Alpha) sees Rohan only
    intern_tasks = role_client.get("/tasks?limit=200", headers=credentials["ai_intern"]).json()
    intern_owners = {t["owner"] for t in intern_tasks["items"]}
    assert intern_owners == {"Rohan Kapoor"}
    assert sum(intern_tasks["counts_per_client"].values()) == intern_tasks["total"]

    # Filtering to another team's member yields 0
    cross_filter = role_client.get(
        "/tasks?owner=Sneha%20Joshi", headers=credentials["ai_engineer"]
    ).json()
    assert cross_filter["total"] == 0
    assert cross_filter["counts_per_client"] == {}

    # Unassigned tasks are invisible to non-admins
    unassigned = db_session.scalar(select(Task).where(Task.owner_id.is_(None)).limit(1))
    assert unassigned is not None
    for actor in ("ai_engineer", "associate_ai_engineer", "ai_intern"):
        tasks = role_client.get("/tasks?limit=200", headers=credentials[actor]).json()
        assert all(t["owner"] is not None for t in tasks["items"])
        resp = role_client.patch(
            f"/tasks/{unassigned.id}/status",
            json={"status": "in_progress"},
            headers=credentials[actor],
        )
        assert resp.status_code == 403


def test_own_task_status_transitions_and_qa_redirect(
    role_client, credentials, db_session
) -> None:
    project_id = db_session.scalar(select(Project.id).limit(1))
    assert project_id is not None

    intern_task = _create_task(db_session, project_id, "rohan@e2m.example", status="todo")
    assoc_task = _create_task(db_session, project_id, "priya@e2m.example", status="todo")
    eng_task = _create_task(db_session, project_id, "aarav@e2m.example", status="todo")

    # Intern: todo -> in_progress -> qa -> done (redirected to qa)
    for task, actor in (
        (intern_task, "ai_intern"),
        (assoc_task, "associate_ai_engineer"),
    ):
        r1 = role_client.patch(
            f"/tasks/{task.id}/status", json={"status": "in_progress"}, headers=credentials[actor]
        )
        assert r1.status_code == 200 and r1.json()["new_status"] == "in_progress"

        r2 = role_client.patch(
            f"/tasks/{task.id}/status", json={"status": "done"}, headers=credentials[actor]
        )
        assert r2.status_code == 200
        assert r2.json()["old_status"] == "in_progress"
        assert r2.json()["new_status"] == "qa"
        assert r2.json()["redirected_to_qa"] is True
        assert r2.json()["message"]

        # Cannot reopen done
        done_task = _create_task(
            db_session,
            project_id,
            "rohan@e2m.example" if actor == "ai_intern" else "priya@e2m.example",
            status="done",
        )
        reopen = role_client.patch(
            f"/tasks/{done_task.id}/status",
            json={"status": "in_progress"},
            headers=credentials[actor],
        )
        assert reopen.status_code == 403

    # AI engineer may set any status on own task, including done and reopening
    e1 = role_client.patch(
        f"/tasks/{eng_task.id}/status",
        json={"status": "done"},
        headers=credentials["ai_engineer"],
    )
    assert e1.status_code == 200 and e1.json()["new_status"] == "done"
    assert e1.json()["redirected_to_qa"] is False

    e2 = role_client.patch(
        f"/tasks/{eng_task.id}/status",
        json={"status": "in_progress"},
        headers=credentials["ai_engineer"],
    )
    assert e2.status_code == 200 and e2.json()["new_status"] == "in_progress"


def test_qa_approval_cross_team_and_allowed_statuses(
    role_client, credentials, db_session
) -> None:
    project_id = db_session.scalar(select(Project.id).limit(1))
    assert project_id is not None

    intern_qa = _create_task(db_session, project_id, "rohan@e2m.example", status="qa")
    intern_wip = _create_task(db_session, project_id, "rohan@e2m.example", status="in_progress")
    assoc_qa = _create_task(db_session, project_id, "priya@e2m.example", status="qa")
    beta_intern_qa = _create_task(db_session, project_id, "meera@e2m.example", status="qa")

    # Cross-team AI engineer cannot touch Team Beta intern's QA task
    assert (
        role_client.patch(
            f"/tasks/{beta_intern_qa.id}/status",
            json={"status": "done"},
            headers=credentials["ai_engineer"],
        ).status_code
        == 403
    )

    # Same-team senior cannot change junior's non-QA task
    assert (
        role_client.patch(
            f"/tasks/{intern_wip.id}/status",
            json={"status": "done"},
            headers=credentials["associate_ai_engineer"],
        ).status_code
        == 403
    )

    # Same-team senior cannot move junior's QA task to todo
    assert (
        role_client.patch(
            f"/tasks/{intern_qa.id}/status",
            json={"status": "todo"},
            headers=credentials["ai_engineer"],
        ).status_code
        == 403
    )

    # Pending review filter
    eng_review = role_client.get(
        "/tasks?pending_review=true&limit=200", headers=credentials["ai_engineer"]
    ).json()
    assert {t["id"] for t in eng_review["items"]} == {intern_qa.id, assoc_qa.id}

    assoc_review = role_client.get(
        "/tasks?pending_review=true&limit=200", headers=credentials["associate_ai_engineer"]
    ).json()
    assert {t["id"] for t in assoc_review["items"]} == {intern_qa.id}

    intern_review = role_client.get(
        "/tasks?pending_review=true&limit=200", headers=credentials["ai_intern"]
    ).json()
    assert intern_review["total"] == 0

    # Check allowed_statuses for associate viewing Team Alpha tasks
    assoc_list = {
        t["id"]: t["allowed_statuses"]
        for t in role_client.get(
            "/tasks?limit=200", headers=credentials["associate_ai_engineer"]
        ).json()["items"]
    }
    assert assoc_list[intern_qa.id] == ["in_progress", "done"]
    assert assoc_list[intern_wip.id] == []
    assert assoc_list[assoc_qa.id] == ["todo", "in_progress", "qa"]

    # Associate sends back intern's QA task -> in_progress
    send_back = role_client.patch(
        f"/tasks/{intern_qa.id}/status",
        json={"status": "in_progress"},
        headers=credentials["associate_ai_engineer"],
    )
    assert send_back.status_code == 200
    assert send_back.json()["new_status"] == "in_progress"

    # AI engineer approves associate's QA task -> done
    approve = role_client.patch(
        f"/tasks/{assoc_qa.id}/status",
        json={"status": "done"},
        headers=credentials["ai_engineer"],
    )
    assert approve.status_code == 200
    assert approve.json()["new_status"] == "done"


def test_reassign_qa_task_resets_to_in_progress_and_qa_overdue(
    role_client, credentials, db_session, monkeypatch
) -> None:
    fixed_today = date(2026, 12, 31)
    monkeypatch.setattr(tracker_service, "get_today_ist", lambda: fixed_today)

    project_id = db_session.scalar(select(Project.id).limit(1))
    assert project_id is not None
    priya = _member_by_email(db_session, "priya@e2m.example")
    qa_task = _create_task(
        db_session,
        project_id,
        "rohan@e2m.example",
        status="qa",
        due_date=fixed_today - timedelta(days=1),
    )

    overdue = role_client.get("/tasks?due=overdue&limit=200", headers=credentials["admin"]).json()
    assert any(t["id"] == qa_task.id for t in overdue["items"])

    # Reassigning QA task to Priya resets it to in_progress
    reassign = role_client.patch(
        f"/tasks/{qa_task.id}/owner",
        json={"owner_id": priya.id},
        headers=credentials["admin"],
    )
    assert reassign.status_code == 200
    assert reassign.json()["old_status"] == "qa"
    assert reassign.json()["new_status"] == "in_progress"
    assert reassign.json()["new_owner_id"] == priya.id


def test_existing_token_uses_current_database_role(
    role_client, credentials, db_session
) -> None:
    member = _member_by_email(db_session, "aarav@e2m.example")
    assert role_client.get("/clients", headers=credentials["ai_engineer"]).status_code == 403

    member.role = "admin"
    member.team_id = None
    db_session.commit()
    assert role_client.get("/clients", headers=credentials["ai_engineer"]).status_code == 200


def test_client_project_task_create_permissions(role_client, credentials) -> None:
    client_name = _unique("Role test client")
    project_id = role_client.get("/projects", headers=credentials["admin"]).json()[0]["id"]
    for actor in ACTORS:
        suffix = uuid4().hex
        client_result = role_client.post(
            "/clients",
            json={"name": f"{client_name} {suffix}"},
            headers=credentials[actor],
        )
        project_result = role_client.post(
            "/projects",
            json={"client": "Brightside Studio", "name": f"Role project {suffix}"},
            headers=credentials[actor],
        )
        task_result = role_client.post(
            "/tasks",
            json={
                "project_id": project_id,
                "title": f"Role task {suffix}",
                "due_date": "2027-01-15",
            },
            headers=credentials[actor],
        )
        expected = 201 if actor in {"admin", "api_key"} else (401 if actor == "anonymous" else 403)
        assert client_result.status_code == expected, client_result.text
        assert project_result.status_code == expected, project_result.text
        assert task_result.status_code == expected, task_result.text


def test_team_member_management_is_admin_user_only(role_client, credentials, db_session) -> None:
    alpha = db_session.scalar(select(Team).where(Team.name == "Team Alpha"))
    beta = db_session.scalar(select(Team).where(Team.name == "Team Beta"))
    assert alpha is not None and beta is not None

    # Non-admin without team rejected
    no_team = role_client.post(
        "/team-members",
        json={
            "name": "No Team",
            "email": "noteam@example.test",
            "password": "member-password-123",
            "role": "ai_intern",
        },
        headers=credentials["admin"],
    )
    assert no_team.status_code == 422

    # Admin with team rejected
    admin_with_team = role_client.post(
        "/team-members",
        json={
            "name": "Bad Admin",
            "email": "badadmin@example.test",
            "password": "member-password-123",
            "role": "admin",
            "team_id": alpha.id,
        },
        headers=credentials["admin"],
    )
    assert admin_with_team.status_code == 422

    created = role_client.post(
        "/team-members",
        json={
            "name": "Managed Member",
            "email": "managed.member@example.test",
            "password": "member-password-123",
            "role": "ai_intern",
            "team_id": alpha.id,
        },
        headers=credentials["admin"],
    )
    assert created.status_code == 201
    assert created.json()["role"] == "ai_intern"
    assert created.json()["team"] == "Team Alpha"
    assert created.json()["is_active"] is True
    assert "password_hash" not in created.json()
    member_id = created.json()["id"]

    # Admin can update role and team
    promoted = role_client.patch(
        f"/team-members/{member_id}",
        json={"role": "associate_ai_engineer", "team_id": beta.id},
        headers=credentials["admin"],
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "associate_ai_engineer"
    assert promoted.json()["team"] == "Team Beta"

    # Only admin JWT can add or update members
    for actor in ACTORS:
        result = role_client.post(
            "/team-members",
            json={
                "name": "Access Matrix Member",
                "email": f"{actor}-{uuid4().hex}@example.test",
                "password": "member-password-123",
                "role": "ai_intern",
                "team_id": alpha.id,
            },
            headers=credentials[actor],
        )
        expected = 201 if actor == "admin" else (401 if actor == "anonymous" else 403)
        expected_patch = 200 if actor == "admin" else (401 if actor == "anonymous" else 403)
        assert result.status_code == expected

        patch = role_client.patch(
            f"/team-members/{member_id}",
            json={"is_active": False},
            headers=credentials[actor],
        )
        assert patch.status_code == expected_patch

    admin = role_client.get("/auth/me", headers=credentials["admin"]).json()
    admin_deactivation = role_client.patch(
        f"/team-members/{admin['id']}",
        json={"is_active": False},
        headers=credentials["admin"],
    )
    assert admin_deactivation.status_code == 403


def test_inactive_member_cannot_login_or_use_existing_token(
    role_client, credentials, db_session
) -> None:
    alpha = db_session.scalar(select(Team).where(Team.name == "Team Alpha"))
    assert alpha is not None
    created = role_client.post(
        "/team-members",
        json={
            "name": "Soon Inactive",
            "email": "soon.inactive@example.test",
            "password": "inactive-password-123",
            "role": "ai_intern",
            "team_id": alpha.id,
        },
        headers=credentials["admin"],
    )
    assert created.status_code == 201
    member_id = created.json()["id"]
    token = _login_header(
        role_client, "soon.inactive@example.test", "inactive-password-123"
    )["Authorization"]

    deactivated = role_client.patch(
        f"/team-members/{member_id}",
        json={"is_active": False},
        headers=credentials["admin"],
    )
    assert deactivated.status_code == 200
    assert (
        role_client.post(
            "/auth/login",
            json={"email": "soon.inactive@example.test", "password": "inactive-password-123"},
        ).status_code
        == 401
    )
    for path in ("/auth/me", "/tasks", "/clients"):
        assert role_client.get(path, headers={"Authorization": token}).status_code == 401


def test_delete_permissions_for_all_roles(role_client, credentials, db_session) -> None:
    client_id = db_session.scalar(select(Client.id).limit(1))
    project_id = db_session.scalar(select(Project.id).limit(1))
    assert client_id is not None and project_id is not None

    for actor in ACTORS:
        task = Task(
            project_id=project_id,
            title=_unique("delete permission task"),
            status="todo",
            due_date=date(2027, 1, 15),
        )
        project = Project(client_id=client_id, name=_unique("delete permission project"))
        client = Client(name=_unique("delete permission client"))
        db_session.add_all([task, project, client])
        db_session.commit()
        db_session.refresh(task)
        db_session.refresh(project)
        db_session.refresh(client)

        expected = 200 if actor in {"admin", "api_key"} else (
            401 if actor == "anonymous" else 403
        )
        assert (
            role_client.delete(
                f"/tasks/{task.id}?confirm=true", headers=credentials[actor]
            ).status_code
            == expected
        )
        assert (
            role_client.delete(
                f"/projects/{project.id}?confirm=true", headers=credentials[actor]
            ).status_code
            == expected
        )
        assert (
            role_client.delete(
                f"/clients/{client.id}?confirm=true", headers=credentials[actor]
            ).status_code
            == expected
        )


def test_reseed_preserves_deletions_inactive_and_role_changes(db_session) -> None:
    seed_data(db_session)
    member = _member_by_email(db_session, "aarav@e2m.example")
    beta = db_session.scalar(select(Team).where(Team.name == "Team Beta"))
    assert beta is not None

    member.role = "associate_ai_engineer"
    member.team_id = beta.id
    member.is_active = False
    db_session.commit()

    seed_data(db_session)
    db_session.refresh(member)
    assert member.role == "associate_ai_engineer"
    assert member.team_id == beta.id
    assert member.is_active is False


def test_migration_0003_preserves_existing_members_and_done_tasks() -> None:
    base_url = get_safe_test_database_url()
    parsed = urlparse(base_url)
    mig_db_name = f"{parsed.path.lstrip('/')}_mig_{uuid4().hex[:8]}"
    admin_url = urlunparse(parsed._replace(path="/postgres"))
    mig_url = urlunparse(parsed._replace(path=f"/{mig_db_name}"))

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.exec_driver_sql(f'CREATE DATABASE "{mig_db_name}"')

    try:
        cfg = Config("alembic.ini")
        cfg.set_main_option("sqlalchemy.url", mig_url)
        command.upgrade(cfg, "0002_team_member_roles")

        mig_engine = create_engine(mig_url)
        try:
            with mig_engine.begin() as conn:
                conn.execute(
                    text(
                        """
                        INSERT INTO team_members (name, email, password_hash, role, is_active)
                        VALUES
                            ('Project Admin', 'admin@e2m.example', 'h', 'admin', true),
                            ('Aarav Mehta', 'aarav@e2m.example', 'h', 'member', true),
                            ('Priya Nair', 'priya@e2m.example', 'h', 'member', true),
                            ('Rohan Kapoor', 'rohan@e2m.example', 'h', 'member', true),
                            ('Sneha Joshi', 'sneha@e2m.example', 'h', 'member', true),
                            ('Vikram Rao', 'vikram@e2m.example', 'h', 'member', true),
                            ('Custom Legacy', 'legacy@e2m.example', 'h', 'member', true)
                        """
                    )
                )
                client_id = conn.execute(
                    text("INSERT INTO clients (name) VALUES ('Mig Client') RETURNING id")
                ).scalar_one()
                project_id = conn.execute(
                    text(
                        "INSERT INTO projects (client_id, name) "
                        "VALUES (:cid, 'Mig Project') RETURNING id"
                    ),
                    {"cid": client_id},
                ).scalar_one()
                conn.execute(
                    text(
                        "INSERT INTO tasks (project_id, title, status, due_date) "
                        "VALUES (:pid, 'Already Done', 'done', '2026-12-30')"
                    ),
                    {"pid": project_id},
                )

            command.upgrade(cfg, "head")

            with mig_engine.connect() as conn:
                rows = conn.execute(
                    text(
                        """
                        SELECT m.email, m.role, t.name AS team_name
                        FROM team_members m
                        LEFT JOIN teams t ON t.id = m.team_id
                        ORDER BY m.email
                        """
                    )
                ).mappings().all()
                by_email = {r["email"]: (r["role"], r["team_name"]) for r in rows}
                assert by_email["admin@e2m.example"] == ("admin", None)
                assert by_email["aarav@e2m.example"] == ("ai_engineer", "Team Alpha")
                assert by_email["priya@e2m.example"] == ("associate_ai_engineer", "Team Alpha")
                assert by_email["rohan@e2m.example"] == ("ai_intern", "Team Alpha")
                assert by_email["sneha@e2m.example"] == ("ai_engineer", "Team Beta")
                assert by_email["vikram@e2m.example"] == ("associate_ai_engineer", "Team Beta")
                assert by_email["legacy@e2m.example"] == ("ai_intern", "Team Alpha")

                done_status = conn.execute(
                    text("SELECT status FROM tasks WHERE title = 'Already Done'")
                ).scalar_one()
                assert done_status == "done"
        finally:
            mig_engine.dispose()
    finally:
        with admin_engine.connect() as conn:
            conn.exec_driver_sql(f'DROP DATABASE IF EXISTS "{mig_db_name}" WITH (FORCE)')
        admin_engine.dispose()


def test_seeded_admin_password_validation_hashes_password(db_session) -> None:
    seed_data(db_session)
    admin = _member_by_email(db_session, "admin@e2m.example")
    assert bcrypt.checkpw(
        get_settings().seed_admin_password.encode("utf-8"),
        admin.password_hash.encode("utf-8"),
    )


def test_role_action_matrix_complete(role_client, credentials, db_session) -> None:
    """Cover remaining role x action matrix cells explicitly."""
    project_id = db_session.scalar(select(Project.id).limit(1))
    assert project_id is not None
    priya = _member_by_email(db_session, "priya@e2m.example")

    # 1. Reassign (PATCH /tasks/{id}/owner) & change due date (PATCH /tasks/{id}/due-date)
    admin_only_target = _create_task(db_session, project_id, "rohan@e2m.example", status="todo")
    for actor in ACTORS:
        expected = 200 if actor in {"admin", "api_key"} else (
            401 if actor == "anonymous" else 403
        )
        owner_resp = role_client.patch(
            f"/tasks/{admin_only_target.id}/owner",
            json={"owner_id": priya.id},
            headers=credentials[actor],
        )
        assert owner_resp.status_code == expected, (actor, owner_resp.text)

        due_resp = role_client.patch(
            f"/tasks/{admin_only_target.id}/due-date",
            json={"due_date": "2027-02-01"},
            headers=credentials[actor],
        )
        assert due_resp.status_code == expected, (actor, due_resp.text)

    # 2. Explicit in_progress -> qa on own tasks for all non-admin roles
    for email, actor in (
        ("aarav@e2m.example", "ai_engineer"),
        ("priya@e2m.example", "associate_ai_engineer"),
        ("rohan@e2m.example", "ai_intern"),
    ):
        task = _create_task(db_session, project_id, email, status="in_progress")
        resp = role_client.patch(
            f"/tasks/{task.id}/status",
            json={"status": "qa"},
            headers=credentials[actor],
        )
        assert resp.status_code == 200
        assert resp.json()["new_status"] == "qa"
        assert resp.json()["redirected_to_qa"] is False

    # 3. Admin and API key can reopen done & update unassigned tasks
    for actor in ("admin", "api_key"):
        done_task = _create_task(db_session, project_id, "rohan@e2m.example", status="done")
        reopen = role_client.patch(
            f"/tasks/{done_task.id}/status",
            json={"status": "in_progress"},
            headers=credentials[actor],
        )
        assert reopen.status_code == 200 and reopen.json()["new_status"] == "in_progress"

        unassigned = _create_task(db_session, project_id, None, status="todo")
        unassigned_resp = role_client.patch(
            f"/tasks/{unassigned.id}/status",
            json={"status": "in_progress"},
            headers=credentials[actor],
        )
        assert unassigned_resp.status_code == 200
        assert unassigned_resp.json()["new_status"] == "in_progress"

    # 4. Unassigned task anonymous -> 401
    anon_unassigned = _create_task(db_session, project_id, None, status="todo")
    assert (
        role_client.patch(
            f"/tasks/{anon_unassigned.id}/status",
            json={"status": "in_progress"},
            headers=credentials["anonymous"],
        ).status_code
        == 401
    )

    # 5. Associate approving intern's QA task, AI engineer approving intern's QA task,
    #    admin approving QA task, AI engineer rejected on junior's non-QA task
    intern_qa_for_assoc = _create_task(db_session, project_id, "rohan@e2m.example", status="qa")
    assert (
        role_client.patch(
            f"/tasks/{intern_qa_for_assoc.id}/status",
            json={"status": "done"},
            headers=credentials["associate_ai_engineer"],
        ).status_code
        == 200
    )

    intern_qa_for_eng = _create_task(db_session, project_id, "rohan@e2m.example", status="qa")
    assert (
        role_client.patch(
            f"/tasks/{intern_qa_for_eng.id}/status",
            json={"status": "done"},
            headers=credentials["ai_engineer"],
        ).status_code
        == 200
    )

    assoc_qa_send_back = _create_task(db_session, project_id, "priya@e2m.example", status="qa")
    eng_send_back_resp = role_client.patch(
        f"/tasks/{assoc_qa_send_back.id}/status",
        json={"status": "in_progress"},
        headers=credentials["ai_engineer"],
    )
    assert eng_send_back_resp.status_code == 200
    assert eng_send_back_resp.json()["old_status"] == "qa"
    assert eng_send_back_resp.json()["new_status"] == "in_progress"

    intern_qa_for_admin = _create_task(db_session, project_id, "rohan@e2m.example", status="qa")
    assert (
        role_client.patch(
            f"/tasks/{intern_qa_for_admin.id}/status",
            json={"status": "done"},
            headers=credentials["admin"],
        ).status_code
        == 200
    )

    assoc_wip = _create_task(db_session, project_id, "priya@e2m.example", status="in_progress")
    assert (
        role_client.patch(
            f"/tasks/{assoc_wip.id}/status",
            json={"status": "done"},
            headers=credentials["ai_engineer"],
        ).status_code
        == 403
    )

    # 6. Cross-team access denied for associate and intern
    beta_intern_qa = _create_task(db_session, project_id, "meera@e2m.example", status="qa")
    for actor in ("associate_ai_engineer", "ai_intern"):
        resp = role_client.patch(
            f"/tasks/{beta_intern_qa.id}/status",
            json={"status": "done"},
            headers=credentials[actor],
        )
        assert resp.status_code == 403, actor

    # 7. Peer/senior task updates rejected for associate & intern
    eng_qa = _create_task(db_session, project_id, "aarav@e2m.example", status="qa")
    for actor in ("associate_ai_engineer", "ai_intern"):
        assert (
            role_client.patch(
                f"/tasks/{eng_qa.id}/status",
                json={"status": "done"},
                headers=credentials[actor],
            ).status_code
            == 403
        )

