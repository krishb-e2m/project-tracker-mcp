from datetime import date
from uuid import uuid4

import bcrypt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.config import get_settings
from app.main import app
from app.models import Client, Project, Task, TeamMember
from seed.load_seed import seed_data

ACTORS = ("admin", "member", "api_key", "anonymous")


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


@pytest.fixture()
def credentials(role_client):
    settings = get_settings()
    admin = role_client.post(
        "/auth/login",
        json={"email": "admin@e2m.example", "password": settings.seed_admin_password},
    )
    member = role_client.post(
        "/auth/login",
        json={"email": "aarav@e2m.example", "password": settings.seed_demo_password},
    )
    assert admin.status_code == member.status_code == 200
    return {
        "admin": {"Authorization": f"Bearer {admin.json()['access_token']}"},
        "member": {"Authorization": f"Bearer {member.json()['access_token']}"},
        "api_key": {"X-API-Key": settings.mcp_api_key},
        "anonymous": {},
    }


def _unique(prefix: str) -> str:
    return f"{prefix} {uuid4().hex}"


def _create_task(db: Session, project_id: int, owner_email: str) -> Task:
    owner_id = db.scalar(
        select(TeamMember.id).where(func.lower(TeamMember.email) == owner_email.lower())
    )
    assert owner_id is not None
    task = Task(
        project_id=project_id,
        owner_id=owner_id,
        title=_unique("role test task"),
        status="todo",
        due_date=date(2027, 1, 15),
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def test_read_permissions_by_role(role_client, credentials) -> None:
    expected = {
        "/clients": {"admin": 200, "member": 403, "api_key": 200, "anonymous": 401},
        "/projects": {"admin": 200, "member": 403, "api_key": 200, "anonymous": 401},
        "/tasks": {"admin": 200, "member": 200, "api_key": 200, "anonymous": 401},
        "/team-members": {"admin": 200, "member": 403, "api_key": 200, "anonymous": 401},
        "/auth/me": {"admin": 200, "member": 200, "api_key": 403, "anonymous": 401},
    }
    for path, role_results in expected.items():
        for actor, status_code in role_results.items():
            response = role_client.get(path, headers=credentials[actor])
            assert response.status_code == status_code, (path, actor, response.text)

    members = role_client.get("/team-members", headers=credentials["admin"]).json()
    assert len(members) == 6
    assert all("password_hash" not in member for member in members)


def test_member_task_list_and_counts_are_owner_scoped(
    role_client, credentials, db_session
) -> None:
    aarav_id = db_session.scalar(
        select(TeamMember.id).where(func.lower(TeamMember.email) == "aarav@e2m.example")
    )
    assert aarav_id is not None
    expected_total = db_session.scalar(
        select(func.count(Task.id)).where(Task.owner_id == aarav_id)
    )

    all_owned = role_client.get(
        "/tasks?limit=200",
        headers=credentials["member"],
    )
    assert all_owned.status_code == 200
    assert all_owned.json()["total"] == expected_total
    assert sum(all_owned.json()["counts_per_client"].values()) == expected_total
    assert all(item["owner"] == "Aarav Mehta" for item in all_owned.json()["items"])

    filtered_to_another_member = role_client.get(
        "/tasks?owner=Priya%20Nair",
        headers=credentials["member"],
    )
    assert filtered_to_another_member.status_code == 200
    assert filtered_to_another_member.json()["total"] == 0
    assert filtered_to_another_member.json()["counts_per_client"] == {}


def test_existing_token_uses_current_database_role(
    role_client, credentials, db_session
) -> None:
    member = db_session.scalar(
        select(TeamMember).where(func.lower(TeamMember.email) == "aarav@e2m.example")
    )
    assert member is not None
    assert role_client.get("/clients", headers=credentials["member"]).status_code == 403

    member.role = "admin"
    db_session.commit()
    assert role_client.get("/clients", headers=credentials["member"]).status_code == 200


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


def test_task_patch_permissions_and_member_ownership(
    role_client, credentials, db_session
) -> None:
    project_id = db_session.scalar(select(Project.id).limit(1))
    assert project_id is not None
    status_task = _create_task(db_session, project_id, "aarav@e2m.example")
    owner_task = _create_task(db_session, project_id, "aarav@e2m.example")
    other_task = _create_task(db_session, project_id, "priya@e2m.example")
    priya_id = db_session.scalar(
        select(TeamMember.id).where(func.lower(TeamMember.email) == "priya@e2m.example")
    )
    assert priya_id is not None
    assignment = role_client.patch(
        f"/tasks/{owner_task.id}/owner",
        json={"owner_id": priya_id},
        headers=credentials["admin"],
    )
    assert assignment.status_code == 200
    assert assignment.json()["new_owner_id"] == priya_id

    for actor in ACTORS:
        status_response = role_client.patch(
            f"/tasks/{status_task.id}/status",
            json={"status": "in_progress"},
            headers=credentials[actor],
        )
        assert status_response.status_code == {
            "admin": 200,
            "member": 200,
            "api_key": 200,
            "anonymous": 401,
        }[actor]

        due_response = role_client.patch(
            f"/tasks/{owner_task.id}/due-date",
            json={"due_date": "2027-01-20"},
            headers=credentials[actor],
        )
        owner_response = role_client.patch(
            f"/tasks/{owner_task.id}/owner",
            json={"owner_id": None},
            headers=credentials[actor],
        )
        expected_admin = 200 if actor in {"admin", "api_key"} else (
            401 if actor == "anonymous" else 403
        )
        assert due_response.status_code == expected_admin
        assert owner_response.status_code == expected_admin

    forbidden = role_client.patch(
        f"/tasks/{other_task.id}/status",
        json={"status": "done"},
        headers=credentials["member"],
    )
    assert forbidden.status_code == 403


def test_team_member_management_is_admin_user_only(role_client, credentials) -> None:
    created = role_client.post(
        "/team-members",
        json={
            "name": "Managed Member",
            "email": "managed.member@example.test",
            "password": "member-password-123",
            "role": "admin",
        },
        headers=credentials["admin"],
    )
    assert created.status_code == 201
    assert created.json()["role"] == "member"
    assert created.json()["is_active"] is True
    assert "password_hash" not in created.json()
    member_id = created.json()["id"]

    too_short = role_client.post(
        "/team-members",
        json={"name": "Short", "email": "short@example.test", "password": "short"},
        headers=credentials["admin"],
    )
    assert too_short.status_code == 422

    duplicate = role_client.post(
        "/team-members",
        json={
            "name": "Duplicate",
            "email": "MANAGED.MEMBER@example.test",
            "password": "member-password-123",
        },
        headers=credentials["admin"],
    )
    assert duplicate.status_code == 409

    for actor in ACTORS:
        result = role_client.post(
            "/team-members",
            json={
                "name": "Access Matrix Member",
                "email": f"{actor}-{uuid4().hex}@example.test",
                "password": "member-password-123",
            },
            headers=credentials[actor],
        )
        expected_post = 201 if actor == "admin" else (401 if actor == "anonymous" else 403)
        expected_patch = 200 if actor == "admin" else (401 if actor == "anonymous" else 403)
        assert result.status_code == expected_post

        patch = role_client.patch(
            f"/team-members/{member_id}",
            json={"is_active": False},
            headers=credentials[actor],
        )
        assert patch.status_code == expected_patch

    reactivated = role_client.patch(
        f"/team-members/{member_id}",
        json={"is_active": True},
        headers=credentials["admin"],
    )
    assert reactivated.status_code == 200
    assert reactivated.json()["is_active"] is True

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
    created = role_client.post(
        "/team-members",
        json={
            "name": "Soon Inactive",
            "email": "soon.inactive@example.test",
            "password": "inactive-password-123",
        },
        headers=credentials["admin"],
    )
    assert created.status_code == 201
    member_id = created.json()["id"]
    login = role_client.post(
        "/auth/login",
        json={"email": "soon.inactive@example.test", "password": "inactive-password-123"},
    )
    token = login.json()["access_token"]

    deactivated = role_client.patch(
        f"/team-members/{member_id}",
        json={"is_active": False},
        headers=credentials["admin"],
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False
    assert role_client.post(
        "/auth/login",
        json={"email": "soon.inactive@example.test", "password": "inactive-password-123"},
    ).status_code == 401
    for path in ("/auth/me", "/tasks", "/clients"):
        response = role_client.get(path, headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401

    project_id = role_client.get("/projects", headers=credentials["admin"]).json()[0]["id"]
    inactive_assignment = role_client.post(
        "/tasks",
        json={
            "project_id": project_id,
            "title": _unique("inactive assignment"),
            "due_date": "2027-01-15",
            "owner": "Soon Inactive",
        },
        headers=credentials["admin"],
    )
    assert inactive_assignment.status_code == 400
    existing_task = db_session.scalar(select(Task).limit(1))
    assert existing_task is not None
    inactive_owner_patch = role_client.patch(
        f"/tasks/{existing_task.id}/owner",
        json={"owner_id": member_id},
        headers=credentials["admin"],
    )
    assert inactive_owner_patch.status_code == 400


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
        task_response = role_client.delete(
            f"/tasks/{task.id}?confirm=true", headers=credentials[actor]
        )
        project_response = role_client.delete(
            f"/projects/{project.id}?confirm=true", headers=credentials[actor]
        )
        client_response = role_client.delete(
            f"/clients/{client.id}?confirm=true", headers=credentials[actor]
        )
        assert task_response.status_code == expected, task_response.text
        assert project_response.status_code == expected, project_response.text
        assert client_response.status_code == expected, client_response.text


def test_delete_confirmation_counts_and_cascade(role_client, credentials, db_session) -> None:
    client = Client(name=_unique("confirm client"))
    db_session.add(client)
    db_session.flush()
    project = Project(client_id=client.id, name=_unique("confirm project"))
    db_session.add(project)
    db_session.flush()
    task = Task(
        project_id=project.id,
        title=_unique("confirm task"),
        status="todo",
        due_date=date(2027, 1, 15),
    )
    db_session.add(task)
    db_session.commit()
    client_id, project_id, task_id = client.id, project.id, task.id

    no_confirm = role_client.delete(
        f"/clients/{client_id}", headers=credentials["admin"]
    )
    assert no_confirm.status_code == 409
    assert no_confirm.json()["detail"]["projects"] == 1
    assert no_confirm.json()["detail"]["tasks"] == 1
    assert no_confirm.json()["detail"]["deleted"] is False
    assert db_session.get(Client, client_id) is not None
    deleted = role_client.delete(
        f"/clients/{client_id}?confirm=true", headers=credentials["admin"]
    )
    assert deleted.status_code == 200
    assert deleted.json()["projects"] == 1
    assert deleted.json()["tasks"] == 1
    assert db_session.get(Client, client_id) is None
    assert db_session.get(Project, project_id) is None
    assert db_session.get(Task, task_id) is None

    project = Project(
        client_id=db_session.scalar(select(Client.id).limit(1)),
        name=_unique("confirm project only"),
    )
    db_session.add(project)
    db_session.flush()
    task = Task(
        project_id=project.id,
        title=_unique("confirm task only"),
        status="todo",
        due_date=date(2027, 1, 15),
    )
    db_session.add(task)
    db_session.commit()
    project_id, task_id = project.id, task.id
    project_no_confirm = role_client.delete(
        f"/projects/{project_id}", headers=credentials["admin"]
    )
    assert project_no_confirm.status_code == 409
    assert project_no_confirm.json()["detail"]["tasks"] == 1
    assert project_no_confirm.json()["detail"]["deleted"] is False
    assert db_session.get(Project, project_id) is not None
    project_deleted = role_client.delete(
        f"/projects/{project_id}?confirm=true", headers=credentials["admin"]
    )
    assert project_deleted.status_code == 200
    assert project_deleted.json()["tasks"] == 1
    assert db_session.get(Task, task_id) is None


def test_delete_previews_require_confirmation_even_without_children(
    role_client, credentials, db_session
) -> None:
    client = Client(name=_unique("empty preview client"))
    db_session.add(client)
    db_session.flush()
    project = Project(client_id=client.id, name=_unique("empty preview project"))
    db_session.add(project)
    db_session.flush()
    task = Task(
        project_id=project.id,
        title=_unique("preview task"),
        status="todo",
        due_date=date(2027, 1, 15),
    )
    db_session.add(task)
    db_session.commit()
    client_id, project_id, task_id = client.id, project.id, task.id

    task_preview = role_client.delete(
        f"/tasks/{task_id}", headers=credentials["admin"]
    )
    assert task_preview.status_code == 409
    assert task_preview.json()["detail"] == {
        "task_id": task_id,
        "title": task.title,
        "client": client.name,
        "project": project.name,
        "confirmation_required": True,
        "deleted": False,
    }
    assert db_session.get(Task, task_id) is not None

    task_deleted = role_client.delete(
        f"/tasks/{task_id}?confirm=true", headers=credentials["admin"]
    )
    assert task_deleted.status_code == 200
    assert task_deleted.json()["deleted"] is True

    project_preview = role_client.delete(
        f"/projects/{project_id}", headers=credentials["admin"]
    )
    assert project_preview.status_code == 409
    assert project_preview.json()["detail"]["tasks"] == 0
    assert project_preview.json()["detail"]["deleted"] is False
    assert db_session.get(Project, project_id) is not None

    project_deleted = role_client.delete(
        f"/projects/{project_id}?confirm=true", headers=credentials["admin"]
    )
    assert project_deleted.status_code == 200

    client_preview = role_client.delete(
        f"/clients/{client_id}", headers=credentials["admin"]
    )
    assert client_preview.status_code == 409
    assert client_preview.json()["detail"]["projects"] == 0
    assert client_preview.json()["detail"]["tasks"] == 0
    assert client_preview.json()["detail"]["deleted"] is False
    assert db_session.get(Client, client_id) is not None

    client_deleted = role_client.delete(
        f"/clients/{client_id}?confirm=true", headers=credentials["admin"]
    )
    assert client_deleted.status_code == 200


def test_reseed_preserves_deletions_and_inactive_members(db_session) -> None:
    seed_data(db_session)
    task = db_session.scalar(
        select(Task).where(func.lower(Task.title) == "update homepage hero and pricing")
    )
    project = db_session.scalar(
        select(Project)
        .join(Client, Project.client_id == Client.id)
        .where(
            func.lower(Client.name) == "brightside studio",
            func.lower(Project.name) == "seo audit q1",
        )
    )
    client = db_session.scalar(
        select(Client).where(func.lower(Client.name) == "pixelforge games")
    )
    member = db_session.scalar(
        select(TeamMember).where(func.lower(TeamMember.email) == "aarav@e2m.example")
    )
    assert task is not None and project is not None and client is not None and member is not None

    task_id, project_id, client_id = task.id, project.id, client.id
    db_session.delete(task)
    db_session.delete(project)
    db_session.delete(client)
    member.is_active = False
    db_session.commit()

    seed_data(db_session)

    assert db_session.get(Task, task_id) is None
    assert db_session.get(Project, project_id) is None
    assert db_session.get(Client, client_id) is None
    db_session.refresh(member)
    assert member.is_active is False


def test_seeded_admin_password_validation_hashes_password(db_session) -> None:
    seed_data(db_session)
    admin = db_session.scalar(
        select(TeamMember).where(func.lower(TeamMember.email) == "admin@e2m.example")
    )
    assert admin is not None
    assert bcrypt.checkpw(
        get_settings().seed_admin_password.encode("utf-8"),
        admin.password_hash.encode("utf-8"),
    )
