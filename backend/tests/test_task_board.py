from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.main import app
from app.models import Client, Project, Task, TeamMember
from app.services import tracker_service
from app.services.auth_service import issue_personal_mcp_key
from seed.load_seed import seed_data


@pytest.fixture()
def authed_client(db_session):
    """FastAPI TestClient with isolated test DB and an admin personal MCP key."""
    seed_data(db_session)
    admin = db_session.scalar(
        select(TeamMember).where(func.lower(TeamMember.email) == "admin@e2m.example")
    )
    assert admin is not None
    raw_key, _ = issue_personal_mcp_key(db_session, admin.id)

    with Session(
        bind=db_session.connection(),
        join_transaction_mode="create_savepoint",
    ) as request_session:

        def _override_get_db():
            yield request_session

        app.dependency_overrides[get_db] = _override_get_db
        try:
            with TestClient(app) as client:
                yield client, {"Authorization": f"Bearer {raw_key}"}
        finally:
            app.dependency_overrides.clear()


def test_list_endpoints_require_auth(authed_client) -> None:
    client, _ = authed_client
    assert client.get("/clients").status_code == 401
    assert client.get("/projects").status_code == 401
    assert client.get("/tasks").status_code == 401


def test_create_endpoints_require_auth(authed_client) -> None:
    client, _ = authed_client
    assert client.post("/clients", json={"name": "Unauthorized"}).status_code == 401
    assert client.post(
        "/projects", json={"client": "Brightside Studio", "name": "Unauthorized"}
    ).status_code == 401
    assert client.post(
        "/tasks",
        json={"project_id": 1, "title": "Unauthorized", "due_date": "2026-12-31"},
    ).status_code == 401
    assert client.patch("/tasks/1/status", json={"status": "done"}).status_code == 401
    assert client.patch(
        "/tasks/1/due-date", json={"due_date": "2026-12-31"}
    ).status_code == 401


def test_create_client_validation_and_duplicate(authed_client) -> None:
    client, headers = authed_client

    created = client.post("/clients", json={"name": "  New S4 Client  "}, headers=headers)
    assert created.status_code == 201
    assert created.json()["name"] == "New S4 Client"
    assert created.json()["id"] > 0

    duplicate = client.post("/clients", json={"name": "new s4 client"}, headers=headers)
    assert duplicate.status_code == 409

    blank = client.post("/clients", json={"name": "  "}, headers=headers)
    assert blank.status_code == 422
    assert "name" in blank.json()["detail"]

    too_long = client.post("/clients", json={"name": "x" * 201}, headers=headers)
    assert too_long.status_code == 422
    assert "name" in too_long.json()["detail"]


def test_create_project_validation_and_duplicate(authed_client) -> None:
    client, headers = authed_client
    payload = {"client": "  Brightside Studio  ", "name": "  S4 Project  "}

    created = client.post("/projects", json=payload, headers=headers)
    assert created.status_code == 201
    assert created.json()["client"] == "Brightside Studio"
    assert created.json()["name"] == "S4 Project"

    duplicate = client.post(
        "/projects", json={"client": "brightside studio", "name": "s4 project"}, headers=headers
    )
    assert duplicate.status_code == 409

    unknown_client = client.post(
        "/projects", json={"client": "Missing Client", "name": "Other"}, headers=headers
    )
    assert unknown_client.status_code == 400
    assert "Brightside Studio" in unknown_client.json()["detail"]

    blank_client = client.post(
        "/projects", json={"client": " ", "name": "Other"}, headers=headers
    )
    assert blank_client.status_code == 422
    assert "client" in blank_client.json()["detail"]

    blank_name = client.post(
        "/projects", json={"client": "Brightside Studio", "name": " "}, headers=headers
    )
    assert blank_name.status_code == 422
    assert "name" in blank_name.json()["detail"]

    long_name = client.post(
        "/projects",
        json={"client": "Brightside Studio", "name": "x" * 201},
        headers=headers,
    )
    assert long_name.status_code == 422
    assert "name" in long_name.json()["detail"]


def test_create_task_validation_and_duplicate(authed_client) -> None:
    client, headers = authed_client
    project = client.post(
        "/projects",
        json={"client": "Brightside Studio", "name": "S4 Task Project"},
        headers=headers,
    )
    assert project.status_code == 201
    project_id = project.json()["id"]

    created = client.post(
        "/tasks",
        json={
            "project_id": project_id,
            "title": "  S4 task  ",
            "due_date": "2027-01-15",
            "owner": "  Aarav Mehta  ",
            "status": "in_progress",
        },
        headers=headers,
    )
    assert created.status_code == 201
    assert created.json()["title"] == "S4 task"
    assert created.json()["owner"] == "Aarav Mehta"
    assert created.json()["status"] == "in_progress"
    assert created.json()["due_date"] == "2027-01-15"

    default_status = client.post(
        "/tasks",
        json={"project_id": project_id, "title": "Default status", "due_date": "2027-01-16"},
        headers=headers,
    )
    assert default_status.status_code == 201
    assert default_status.json()["status"] == "todo"
    assert default_status.json()["owner"] is None

    duplicate = client.post(
        "/tasks",
        json={"project_id": project_id, "title": "s4 TASK", "due_date": "2027-01-15"},
        headers=headers,
    )
    assert duplicate.status_code == 409

    unknown_project = client.post(
        "/tasks",
        json={"project_id": 999999, "title": "Missing project", "due_date": "2027-01-15"},
        headers=headers,
    )
    assert unknown_project.status_code == 404

    unknown_owner = client.post(
        "/tasks",
        json={
            "project_id": project_id,
            "title": "Unknown owner",
            "due_date": "2027-01-15",
            "owner": "Nobody Here",
        },
        headers=headers,
    )
    assert unknown_owner.status_code == 400
    assert "Aarav Mehta" in unknown_owner.json()["detail"]

    bad_date = client.post(
        "/tasks",
        json={"project_id": project_id, "title": "Bad date", "due_date": "not-a-date"},
        headers=headers,
    )
    assert bad_date.status_code == 422
    assert "due_date" in str(bad_date.json()["detail"])

    bad_status = client.post(
        "/tasks",
        json={
            "project_id": project_id,
            "title": "Bad status",
            "due_date": "2027-01-15",
            "status": "blocked",
        },
        headers=headers,
    )
    assert bad_status.status_code == 422
    assert "status" in str(bad_status.json()["detail"])

    blank_title = client.post(
        "/tasks",
        json={"project_id": project_id, "title": " ", "due_date": "2027-01-15"},
        headers=headers,
    )
    assert blank_title.status_code == 422
    assert "title" in blank_title.json()["detail"]

    long_title = client.post(
        "/tasks",
        json={
            "project_id": project_id,
            "title": "x" * 201,
            "due_date": "2027-01-15",
        },
        headers=headers,
    )
    assert long_title.status_code == 422
    assert "title" in long_title.json()["detail"]

    blank_owner = client.post(
        "/tasks",
        json={
            "project_id": project_id,
            "title": "Blank owner",
            "due_date": "2027-01-15",
            "owner": " ",
        },
        headers=headers,
    )
    assert blank_owner.status_code == 422
    assert "owner" in blank_owner.json()["detail"]


def test_update_task_status_and_due_date(authed_client) -> None:
    client, headers = authed_client
    project_id = client.get("/projects", headers=headers).json()[0]["id"]
    created = client.post(
        "/tasks",
        json={"project_id": project_id, "title": "S6 update target", "due_date": "2027-01-10"},
        headers=headers,
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    status_update = client.patch(
        f"/tasks/{task_id}/status",
        json={"status": "in_progress"},
        headers=headers,
    )
    assert status_update.status_code == 200
    assert status_update.json() == {
        "task_id": task_id,
        "old_status": "todo",
        "new_status": "in_progress",
        "redirected_to_qa": False,
        "message": None,
    }

    due_date_update = client.patch(
        f"/tasks/{task_id}/due-date",
        json={"due_date": "2027-01-12"},
        headers=headers,
    )
    assert due_date_update.status_code == 200
    assert due_date_update.json() == {
        "task_id": task_id,
        "old_due_date": "2027-01-10",
        "new_due_date": "2027-01-12",
    }

    bad_status = client.patch(
        f"/tasks/{task_id}/status",
        json={"status": "blocked"},
        headers=headers,
    )
    assert bad_status.status_code == 422
    assert "status" in str(bad_status.json()["detail"])
    bad_date = client.patch(
        f"/tasks/{task_id}/due-date",
        json={"due_date": "not-a-date"},
        headers=headers,
    )
    assert bad_date.status_code == 422
    assert "due_date" in str(bad_date.json()["detail"])

    missing_status = client.patch(
        "/tasks/999999/status",
        json={"status": "done"},
        headers=headers,
    )
    assert missing_status.status_code == 404
    missing_due_date = client.patch(
        "/tasks/999999/due-date",
        json={"due_date": "2027-01-12"},
        headers=headers,
    )
    assert missing_due_date.status_code == 404


def test_clients_and_projects_endpoints(authed_client) -> None:
    client, headers = authed_client

    clients_resp = client.get("/clients", headers=headers)
    assert clients_resp.status_code == 200
    client_names = [c["name"] for c in clients_resp.json()]
    assert len(client_names) == 5
    assert client_names == sorted(client_names)
    assert "Brightside Studio" in client_names

    projects_resp = client.get("/projects", headers=headers)
    assert projects_resp.status_code == 200
    assert len(projects_resp.json()) == 12

    filtered_resp = client.get("/projects", params={"client": "brightside studio"}, headers=headers)
    assert filtered_resp.status_code == 200
    assert len(filtered_resp.json()) == 3
    assert all(p["client"] == "Brightside Studio" for p in filtered_resp.json())

    bad_resp = client.get("/projects", params={"client": "Missing Client"}, headers=headers)
    assert bad_resp.status_code == 400
    assert "Brightside Studio" in bad_resp.json()["detail"]


def test_date_boundaries_overdue_and_this_week(db_session, monkeypatch, authed_client) -> None:
    # Fixed Wednesday: 2026-12-30 (Monday 2026-12-28 .. Sunday 2027-01-03)
    fixed_today = date(2026, 12, 30)
    monkeypatch.setattr(tracker_service, "get_today_ist", lambda: fixed_today)

    client = Client(name="Boundary Test Co")
    db_session.add(client)
    db_session.flush()
    project = Project(client_id=client.id, name="Boundary Project")
    db_session.add(project)
    db_session.flush()

    samples = [
        ("Last Sunday todo", "todo", date(2026, 12, 27)),
        ("Monday todo", "todo", date(2026, 12, 28)),
        ("Yesterday in progress", "in_progress", date(2026, 12, 29)),
        ("Yesterday done", "done", date(2026, 12, 29)),
        ("Today todo", "todo", date(2026, 12, 30)),
        ("Sunday todo", "todo", date(2027, 1, 3)),
        ("Sunday done", "done", date(2027, 1, 3)),
        ("Next Monday todo", "todo", date(2027, 1, 4)),
    ]
    for title, status, due in samples:
        db_session.add(Task(project_id=project.id, title=title, status=status, due_date=due))
    db_session.flush()

    overdue = tracker_service.list_tasks(
        db_session, client_name="Boundary Test Co", due="overdue"
    )
    overdue_titles = [t["title"] for t in overdue["items"]]
    assert overdue_titles == [
        "Last Sunday todo",
        "Monday todo",
        "Yesterday in progress",
    ]
    assert overdue["today"] == fixed_today

    this_week = tracker_service.list_tasks(
        db_session, client_name="Boundary Test Co", due="this_week"
    )
    this_week_titles = [t["title"] for t in this_week["items"]]
    assert this_week_titles == [
        "Monday todo",
        "Yesterday in progress",
        "Today todo",
        "Sunday todo",
    ]

    api_client, headers = authed_client
    calendar_week = api_client.get(
        "/tasks",
        params={"client": "Boundary Test Co", "due": "calendar_week"},
        headers=headers,
    )
    assert calendar_week.status_code == 200
    assert calendar_week.json()["total"] == 6
    assert {task["title"] for task in calendar_week.json()["items"]} == {
        "Monday todo",
        "Yesterday in progress",
        "Yesterday done",
        "Today todo",
        "Sunday todo",
        "Sunday done",
    }


def test_task_filters_client_owner_status_search(authed_client) -> None:
    client, headers = authed_client

    by_client = client.get("/tasks", params={"client": "brightside studio"}, headers=headers)
    assert by_client.status_code == 200
    assert by_client.json()["total"] == 15
    assert by_client.json()["counts_per_client"] == {"Brightside Studio": 15}
    dates = [item["due_date"] for item in by_client.json()["items"]]
    assert dates == sorted(dates)

    by_owner = client.get("/tasks", params={"owner": "aarav mehta"}, headers=headers)
    assert by_owner.status_code == 200
    assert all(item["owner"] == "Aarav Mehta" for item in by_owner.json()["items"])

    by_status = client.get("/tasks", params={"status": "done"}, headers=headers)
    assert by_status.status_code == 200
    assert all(item["status"] == "done" for item in by_status.json()["items"])

    by_search = client.get("/tasks", params={"search": "homepage"}, headers=headers)
    assert by_search.status_code == 200
    assert by_search.json()["total"] >= 1
    assert any("homepage" in item["title"].lower() for item in by_search.json()["items"])


def test_unknown_client_and_owner_errors(authed_client) -> None:
    client, headers = authed_client

    bad_client = client.get("/tasks", params={"client": "Unknown Co"}, headers=headers)
    assert bad_client.status_code == 400
    assert "Brightside Studio" in bad_client.json()["detail"]

    bad_owner = client.get("/tasks", params={"owner": "Nobody Here"}, headers=headers)
    assert bad_owner.status_code == 400
    assert "Aarav Mehta" in bad_owner.json()["detail"]


def test_limit_and_truncation(authed_client, db_session) -> None:
    client, headers = authed_client
    expected_total = db_session.scalar(select(func.count(Task.id)))
    assert expected_total == 60

    limited = client.get("/tasks", params={"limit": 5}, headers=headers)
    assert limited.status_code == 200
    body = limited.json()
    assert len(body["items"]) == 5
    assert body["total"] == 60
    assert body["truncated"] is True
    assert sum(body["counts_per_client"].values()) == 60

    full = client.get("/tasks", params={"limit": 200}, headers=headers)
    assert full.status_code == 200
    assert len(full.json()["items"]) == 60
    assert full.json()["truncated"] is False

    too_high = client.get("/tasks", params={"limit": 201}, headers=headers)
    assert too_high.status_code == 422
