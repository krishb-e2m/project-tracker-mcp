from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.deps import get_db
from app.config import get_settings
from app.main import app
from app.models import Client, Project, Task
from app.services import tracker_service
from seed.load_seed import seed_data


@pytest.fixture()
def authed_client(db_session):
    """FastAPI TestClient with isolated test DB and X-API-Key header."""
    seed_data(db_session)

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as client:
        yield client, {"X-API-Key": get_settings().mcp_api_key}
    app.dependency_overrides.clear()


def test_list_endpoints_require_auth(authed_client) -> None:
    client, _ = authed_client
    assert client.get("/clients").status_code == 401
    assert client.get("/projects").status_code == 401
    assert client.get("/tasks").status_code == 401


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


def test_date_boundaries_overdue_and_this_week(db_session, monkeypatch) -> None:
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
