import io
import json
import time
from urllib.error import HTTPError, URLError

import anyio
import pytest
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError
from starlette.testclient import TestClient

import server
import tracker_api

TEST_KEY = "ptm_test_stdio_key"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def stdio_personal_key(monkeypatch):
    monkeypatch.setenv("MCP_PERSONAL_KEY", TEST_KEY)


@pytest.fixture
async def client():
    async with Client(server.mcp, raise_exceptions=True) as connected_client:
        yield connected_client


def task_list(
    items: list[dict] | None = None,
    *,
    total: int | None = None,
    truncated: bool = False,
) -> dict:
    if items is None:
        items = [
            {
                "id": 4,
                "title": "Homepage copy",
                "status": "todo",
                "due_date": "2026-12-28",
                "client": "Brightside Studio",
                "project": "Website",
                "owner": "Aarav Mehta",
            }
        ]
    result_total = len(items) if total is None else total
    return {
        "items": items,
        "total": result_total,
        "counts_per_client": {"Brightside Studio": result_total} if result_total else {},
        "truncated": truncated,
        "today": "2026-12-29",
    }


@pytest.mark.anyio
async def test_all_tools_have_typed_schemas_and_descriptions(client) -> None:
    tools = await client.list_tools()
    tool_map = {tool.name: tool.model_dump(by_alias=True) for tool in tools.tools}

    assert set(tool_map) == {
        "list_projects",
        "get_overdue_tasks",
        "search_tasks",
        "create_task",
        "update_task_status",
        "update_task_due_date",
        "update_task_owner",
        "delete_task",
        "delete_project",
        "delete_client",
    }
    assert all(
        "Use when:" in tool["description"] and "Returns:" in tool["description"]
        for tool in tool_map.values()
    )
    search_schema = tool_map["search_tasks"]["inputSchema"]
    assert set(search_schema["properties"]) == {
        "query",
        "client_name",
        "owner_name",
        "status",
        "due",
        "pending_review",
    }
    assert '"todo"' in json.dumps(search_schema["properties"]["status"])
    assert '"qa"' in json.dumps(search_schema["properties"]["status"])
    assert '"this_week"' in json.dumps(search_schema["properties"]["due"])
    create_schema = tool_map["create_task"]["inputSchema"]
    assert set(create_schema["properties"]) == {"project_id", "title", "due_date", "owner_name"}
    assert create_schema["properties"]["due_date"]["format"] == "date"
    assert "owner_name" not in create_schema.get("required", [])
    assert set(tool_map["update_task_status"]["inputSchema"]["properties"]) == {
        "task_id",
        "status",
    }
    assert set(tool_map["update_task_due_date"]["inputSchema"]["properties"]) == {
        "task_id",
        "due_date",
    }
    assert set(tool_map["update_task_owner"]["inputSchema"]["properties"]) == {
        "task_id",
        "owner_name",
    }
    assert set(tool_map["delete_task"]["inputSchema"]["properties"]) == {
        "task_id",
        "confirm",
    }
    assert set(tool_map["delete_project"]["inputSchema"]["properties"]) == {
        "project_id",
        "confirm",
    }
    assert set(tool_map["delete_client"]["inputSchema"]["properties"]) == {
        "client_name",
        "confirm",
    }
    for name in ("delete_task", "delete_project", "delete_client"):
        assert tool_map[name]["inputSchema"]["properties"]["confirm"]["default"] is False
        assert tool_map[name]["annotations"]["destructiveHint"] is True
        assert "show the returned preview" in tool_map[name]["description"].casefold()
        assert "clear" in tool_map[name]["description"]


@pytest.mark.anyio
async def test_resources_and_prompts_are_registered(client) -> None:
    resources = await client.list_resources()
    prompts = await client.list_prompts()

    assert {resource.uri for resource in resources.resources} == {
        "tracker://clients",
        "tracker://team",
    }
    assert {prompt.name for prompt in prompts.prompts} == {
        "weekly_client_summary",
        "daily_standup",
    }


@pytest.mark.anyio
async def test_list_projects_returns_project_ids_and_client_filter(client, monkeypatch) -> None:
    calls = []

    def fake_get_json(path, params=None, *, token):
        calls.append((path, params, token))
        return [
            {"id": 3, "name": "Website", "client": "Brightside Studio", "created_at": "ignored"}
        ]

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)
    result = await client.call_tool("list_projects", {"client_name": "Brightside Studio"})

    assert calls == [("/projects", {"client": "Brightside Studio"}, TEST_KEY)]
    assert result.structured_content == {
        "total": 1,
        "projects": [{"id": 3, "name": "Website", "client": "Brightside Studio"}],
    }


@pytest.mark.anyio
async def test_get_overdue_tasks_returns_counts_and_tasks(client, monkeypatch) -> None:
    calls = []

    def fake_get_json(path, params=None, *, token):
        calls.append((path, params, token))
        return task_list()

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)
    result = await client.call_tool("get_overdue_tasks", {})

    assert calls == [("/tasks", {"due": "overdue"}, TEST_KEY)]
    assert result.structured_content == {
        "today": "2026-12-29",
        "total": 1,
        "counts_per_client": {"Brightside Studio": 1},
        "truncated": False,
        "tasks": task_list()["items"],
    }


@pytest.mark.anyio
async def test_search_tasks_maps_filters_and_returns_task_ids(client, monkeypatch) -> None:
    calls = []

    def fake_get_json(path, params=None, *, token):
        calls.append((path, params, token))
        return task_list()

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)
    result = await client.call_tool(
        "search_tasks",
        {
            "query": "homepage",
            "client_name": "Brightside Studio",
            "owner_name": "Aarav Mehta",
            "status": "todo",
            "due": "this_week",
        },
    )

    assert calls == [
        (
            "/tasks",
            {
                "search": "homepage",
                "client": "Brightside Studio",
                "owner": "Aarav Mehta",
                "status": "todo",
                "due": "this_week",
            },
            TEST_KEY,
        )
    ]
    assert result.structured_content == {
        "total": 1,
        "truncated": False,
        "tasks": task_list()["items"],
    }


@pytest.mark.anyio
async def test_search_tasks_supports_owner_me_and_pending_review(client, monkeypatch) -> None:
    calls = []

    def fake_get_json(path, params=None, *, token):
        calls.append((path, params, token))
        if path == "/auth/me":
            return {
                "id": 2,
                "name": "Aarav Mehta",
                "email": "aarav@e2m.example",
                "role": "ai_engineer",
            }
        return task_list()

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)
    result = await client.call_tool(
        "search_tasks",
        {"owner_name": "me", "pending_review": True},
    )

    assert calls == [
        ("/auth/me", None, TEST_KEY),
        (
            "/tasks",
            {"owner": "Aarav Mehta", "pending_review": "true"},
            TEST_KEY,
        ),
    ]
    assert result.structured_content["total"] == 1


@pytest.mark.anyio
async def test_create_task_maps_owner_and_returns_created_task(client, monkeypatch) -> None:
    calls = []

    def fake_post_json(path, payload, *, token):
        calls.append((path, payload, token))
        return {
            "id": 8,
            "title": "New homepage task",
            "status": "todo",
            "due_date": "2027-01-10",
            "client": "Brightside Studio",
            "project": "Website",
            "owner": "Aarav Mehta",
        }

    monkeypatch.setattr(tracker_api, "post_json", fake_post_json)
    result = await client.call_tool(
        "create_task",
        {
            "project_id": 3,
            "title": "New homepage task",
            "due_date": "2027-01-10",
            "owner_name": "Aarav Mehta",
        },
    )

    assert calls == [
        (
            "/tasks",
            {
                "project_id": 3,
                "title": "New homepage task",
                "due_date": "2027-01-10",
                "owner": "Aarav Mehta",
            },
            TEST_KEY,
        )
    ]
    assert result.structured_content == {
        "id": 8,
        "title": "New homepage task",
        "status": "todo",
        "due_date": "2027-01-10",
        "client": "Brightside Studio",
        "project": "Website",
        "owner": "Aarav Mehta",
    }


@pytest.mark.anyio
async def test_update_tools_return_old_and_new_values(client, monkeypatch) -> None:
    calls = []

    def fake_patch_json(path, payload, *, token):
        calls.append((path, payload, token))
        if path.endswith("/status"):
            return {
                "task_id": 4,
                "old_status": "todo",
                "new_status": "qa",
                "redirected_to_qa": True,
                "message": "Sent to QA instead of done.",
            }
        return {
            "task_id": 4,
            "old_due_date": "2027-01-10",
            "new_due_date": "2027-01-12",
        }

    monkeypatch.setattr(tracker_api, "patch_json", fake_patch_json)
    status_result = await client.call_tool(
        "update_task_status",
        {"task_id": 4, "status": "done"},
    )
    due_date_result = await client.call_tool(
        "update_task_due_date",
        {"task_id": 4, "due_date": "2027-01-12"},
    )

    assert calls == [
        ("/tasks/4/status", {"status": "done"}, TEST_KEY),
        ("/tasks/4/due-date", {"due_date": "2027-01-12"}, TEST_KEY),
    ]
    assert status_result.structured_content == {
        "task_id": 4,
        "old_status": "todo",
        "new_status": "qa",
        "redirected_to_qa": True,
        "message": "Sent to QA instead of done.",
    }
    assert due_date_result.structured_content == {
        "task_id": 4,
        "old_due_date": "2027-01-10",
        "new_due_date": "2027-01-12",
    }


@pytest.mark.anyio
async def test_update_task_owner_assigns_and_unassigns(client, monkeypatch) -> None:
    members = [
        {
            "id": 5,
            "name": "Aarav Mehta",
            "email": "aarav@example.test",
            "role": "ai_engineer",
            "is_active": True,
            "password_hash": "must not be returned",
        },
        {
            "id": 6,
            "name": "Inactive Member",
            "email": "inactive@example.test",
            "role": "ai_intern",
            "is_active": False,
        },
    ]
    calls = []

    def fake_get_json(path, params=None, *, token):
        calls.append(("GET", path, params, token))
        return members

    def fake_patch_json(path, payload, *, token):
        calls.append(("PATCH", path, payload, token))
        owner_id = payload["owner_id"]
        return {
            "task_id": 4,
            "old_owner_id": 5 if owner_id is None else None,
            "new_owner_id": owner_id,
        }

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)
    monkeypatch.setattr(tracker_api, "patch_json", fake_patch_json)

    assigned = await client.call_tool(
        "update_task_owner",
        {"task_id": 4, "owner_name": "Aarav Mehta"},
    )
    unassigned = await client.call_tool(
        "update_task_owner",
        {"task_id": 4, "owner_name": None},
    )

    assert assigned.structured_content == {
        "task_id": 4,
        "old_owner_id": None,
        "new_owner_id": 5,
        "old_owner": None,
        "new_owner": "Aarav Mehta",
    }
    assert unassigned.structured_content == {
        "task_id": 4,
        "old_owner_id": 5,
        "new_owner_id": None,
        "old_owner": "Aarav Mehta",
        "new_owner": None,
    }
    assert calls == [
        ("GET", "/team-members", None, TEST_KEY),
        ("PATCH", "/tasks/4/owner", {"owner_id": 5}, TEST_KEY),
        ("GET", "/team-members", None, TEST_KEY),
        ("PATCH", "/tasks/4/owner", {"owner_id": None}, TEST_KEY),
    ]


@pytest.mark.anyio
async def test_update_task_owner_rejects_unknown_or_inactive_names(client, monkeypatch) -> None:
    monkeypatch.setattr(
        tracker_api,
        "get_json",
        lambda path, params=None, *, token: [
            {
                "id": 5,
                "name": "Active Member",
                "email": "active@example.test",
                "role": "ai_engineer",
                "is_active": True,
            },
            {
                "id": 6,
                "name": "Inactive Member",
                "email": "inactive@example.test",
                "role": "ai_intern",
                "is_active": False,
            },
        ],
    )
    patches = []
    monkeypatch.setattr(
        tracker_api,
        "patch_json",
        lambda path, payload, *, token: patches.append((path, payload, token)),
    )

    result = await client.call_tool(
        "update_task_owner",
        {"task_id": 4, "owner_name": "Inactive Member"},
    )

    assert result.is_error
    assert "Valid active owners: Active Member" in result.content[0].text
    assert patches == []


@pytest.mark.anyio
async def test_delete_tools_return_previews_without_confirming(client, monkeypatch) -> None:
    previews = {
        "/tasks/4": {
            "task_id": 4,
            "title": "Homepage copy",
            "client": "Brightside Studio",
            "project": "Website",
            "confirmation_required": True,
            "deleted": False,
        },
        "/projects/3": {
            "project_id": 3,
            "name": "Website",
            "client": "Brightside Studio",
            "tasks": 2,
            "confirmation_required": True,
            "deleted": False,
        },
        "/clients/1": {
            "client_id": 1,
            "name": "Brightside Studio",
            "projects": 3,
            "tasks": 15,
            "confirmation_required": True,
            "deleted": False,
        },
    }
    calls = []

    def fake_get_json(path, params=None, *, token):
        assert path == "/clients"
        assert token == TEST_KEY
        return [{"id": 1, "name": "Brightside Studio"}]

    def fake_delete_json(path, params, *, token):
        calls.append((path, params, token))
        return previews[path]

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)
    monkeypatch.setattr(tracker_api, "delete_json", fake_delete_json)

    results = [
        await client.call_tool("delete_task", {"task_id": 4}),
        await client.call_tool("delete_project", {"project_id": 3}),
        await client.call_tool("delete_client", {"client_name": "Brightside Studio"}),
    ]

    assert [result.structured_content for result in results] == list(previews.values())
    assert calls == [
        ("/tasks/4", {"confirm": "false"}, TEST_KEY),
        ("/projects/3", {"confirm": "false"}, TEST_KEY),
        ("/clients/1", {"confirm": "false"}, TEST_KEY),
    ]


@pytest.mark.anyio
async def test_delete_tools_confirm_only_when_requested(client, monkeypatch) -> None:
    results = {
        "/tasks/4": {
            "task_id": 4,
            "title": "Homepage copy",
            "client": "Brightside Studio",
            "project": "Website",
            "confirmation_required": False,
            "deleted": True,
        },
        "/projects/3": {
            "project_id": 3,
            "name": "Website",
            "client": "Brightside Studio",
            "tasks": 2,
            "confirmation_required": False,
            "deleted": True,
        },
        "/clients/1": {
            "client_id": 1,
            "name": "Brightside Studio",
            "projects": 3,
            "tasks": 15,
            "confirmation_required": False,
            "deleted": True,
        },
    }
    calls = []
    monkeypatch.setattr(
        tracker_api,
        "get_json",
        lambda path, params=None, *, token: [{"id": 1, "name": "Brightside Studio"}],
    )

    def fake_delete_json(path, params, *, token):
        calls.append((path, params, token))
        return results[path]

    monkeypatch.setattr(tracker_api, "delete_json", fake_delete_json)

    await client.call_tool("delete_task", {"task_id": 4, "confirm": True})
    await client.call_tool("delete_project", {"project_id": 3, "confirm": True})
    await client.call_tool(
        "delete_client",
        {"client_name": "Brightside Studio", "confirm": True},
    )

    assert calls == [
        ("/tasks/4", {"confirm": "true"}, TEST_KEY),
        ("/projects/3", {"confirm": "true"}, TEST_KEY),
        ("/clients/1", {"confirm": "true"}, TEST_KEY),
    ]


@pytest.mark.anyio
async def test_delete_client_unknown_name_lists_valid_names(client, monkeypatch) -> None:
    monkeypatch.setattr(
        tracker_api,
        "get_json",
        lambda path, params=None, *, token: [{"id": 1, "name": "Brightside Studio"}],
    )
    delete_calls = []
    monkeypatch.setattr(
        tracker_api,
        "delete_json",
        lambda path, params, *, token: delete_calls.append((path, params, token)),
    )

    result = await client.call_tool(
        "delete_client",
        {"client_name": "Unknown Studio"},
    )

    assert result.is_error
    assert "Valid clients: Brightside Studio" in result.content[0].text
    assert delete_calls == []


@pytest.mark.anyio
async def test_clients_resource_includes_projects(client, monkeypatch) -> None:
    calls = []

    def fake_get_json(path, params=None, *, token):
        calls.append((path, token))
        if path == "/clients":
            return [
                {"id": 1, "name": "Brightside Studio"},
                {"id": 2, "name": "Cedar & Co"},
            ]
        return [
            {"id": 3, "name": "Website", "client": "Brightside Studio"},
            {"id": 4, "name": "Email", "client": "Cedar & Co"},
        ]

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)
    result = await client.read_resource("tracker://clients")
    content = json.loads(result.contents[0].text)

    assert calls == [("/clients", TEST_KEY), ("/projects", TEST_KEY)]
    assert content == {
        "clients": [
            {
                "id": 1,
                "name": "Brightside Studio",
                "projects": [{"id": 3, "name": "Website"}],
            },
            {
                "id": 2,
                "name": "Cedar & Co",
                "projects": [{"id": 4, "name": "Email"}],
            },
        ]
    }


@pytest.mark.anyio
async def test_team_resource_counts_and_excludes_password_data(client, monkeypatch) -> None:
    calls = []

    def fake_get_json(path, params=None, *, token):
        calls.append((path, token))
        if path == "/team-members":
            return [
                {
                    "id": 5,
                    "name": "Aarav Mehta",
                    "email": "aarav@example.test",
                    "role": "ai_engineer",
                    "is_active": True,
                    "password_hash": "must not be returned",
                },
                {
                    "id": 6,
                    "name": "Inactive Member",
                    "email": "inactive@example.test",
                    "role": "ai_intern",
                    "is_active": False,
                },
            ]
        return task_list()

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)
    result = await client.read_resource("tracker://team")
    serialized = result.contents[0].text
    content = json.loads(serialized)

    assert calls and all(token == TEST_KEY for _, token in calls)
    assert content["today"] == "2026-12-29"
    assert content["open_task_counts_truncated"] is False
    assert content["overdue_task_counts_truncated"] is False
    assert content["members"] == [
        {
            "id": 5,
            "name": "Aarav Mehta",
            "email": "aarav@example.test",
            "role": "ai_engineer",
            "is_active": True,
            "open_task_count": 1,
            "overdue_task_count": 1,
        },
        {
            "id": 6,
            "name": "Inactive Member",
            "email": "inactive@example.test",
            "role": "ai_intern",
            "is_active": False,
            "open_task_count": 0,
            "overdue_task_count": 0,
        },
    ]
    assert "password_hash" not in serialized


@pytest.mark.anyio
async def test_team_resource_omits_incomplete_counts_when_tasks_truncate(
    client, monkeypatch
) -> None:
    def fake_get_json(path, params=None, *, token):
        if path == "/team-members":
            return [
                {
                    "id": 5,
                    "name": "Aarav Mehta",
                    "email": "aarav@example.test",
                    "role": "ai_engineer",
                    "is_active": True,
                }
            ]
        return task_list(total=250, truncated=True)

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)
    result = await client.read_resource("tracker://team")
    content = json.loads(result.contents[0].text)

    assert content["open_task_counts_truncated"] is True
    assert content["overdue_task_counts_truncated"] is True
    assert content["members"][0]["open_task_count"] is None
    assert content["members"][0]["overdue_task_count"] is None


@pytest.mark.anyio
async def test_weekly_client_summary_includes_done_due_this_week(client, monkeypatch) -> None:
    overdue_task = {
        "id": 5,
        "title": "Overdue follow-up",
        "status": "todo",
        "due_date": "2026-12-28",
        "client": "Brightside Studio",
        "project": "Website",
        "owner": "Aarav Mehta",
    }
    due_task = {
        **overdue_task,
        "id": 6,
        "title": "Current week work",
        "status": "in_progress",
        "due_date": "2026-12-30",
    }
    done_task = {
        **overdue_task,
        "id": 7,
        "title": "Due this week but done",
        "status": "done",
        "due_date": "2026-12-31",
    }
    calls = []

    def fake_get_json(path, params=None, *, token):
        calls.append((path, params, token))
        if path == "/clients":
            return [{"id": 1, "name": "Brightside Studio"}]
        if params["due"] == "overdue":
            return task_list([overdue_task], total=80, truncated=True)
        if params["due"] == "this_week":
            return task_list([due_task])
        return task_list([done_task])

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)
    result = await client.get_prompt(
        "weekly_client_summary",
        {"client_name": "brightside studio"},
    )
    text = result.messages[0].content.text

    assert "#5 Overdue follow-up" in text
    assert "#6 Current week work" in text
    assert "#7 Due this week but done" in text
    assert "Done tasks due this week (completion dates are not stored" in text
    assert "The task list is truncated; showing 1 of 80." in text
    assert "completed this week" not in text.casefold()
    assert calls == [
        ("/clients", None, TEST_KEY),
        ("/tasks", {"client": "Brightside Studio", "due": "overdue", "limit": "50"}, TEST_KEY),
        ("/tasks", {"client": "Brightside Studio", "due": "this_week", "limit": "50"}, TEST_KEY),
        (
            "/tasks",
            {
                "client": "Brightside Studio",
                "status": "done",
                "due": "calendar_week",
                "limit": "50",
            },
            TEST_KEY,
        ),
    ]


@pytest.mark.anyio
async def test_weekly_client_summary_unknown_name_lists_valid_names(client, monkeypatch) -> None:
    monkeypatch.setattr(
        tracker_api,
        "get_json",
        lambda path, params=None, *, token: [{"id": 1, "name": "Brightside Studio"}],
    )

    result = await client.get_prompt(
        "weekly_client_summary",
        {"client_name": "Unknown Studio"},
    )
    assert "Unknown client 'Unknown Studio'" in result.messages[0].content.text
    assert "Valid clients: Brightside Studio" in result.messages[0].content.text


@pytest.mark.anyio
async def test_daily_standup_groups_unassigned_tasks_and_reports_truncation(
    client, monkeypatch
) -> None:
    overdue_tasks = [
        {
            "id": 5,
            "title": "Overdue assigned",
            "status": "todo",
            "due_date": "2026-12-28",
            "client": "Brightside Studio",
            "project": "Website",
            "owner": "Aarav Mehta",
        },
        {
            "id": 6,
            "title": "Overdue unassigned",
            "status": "in_progress",
            "due_date": "2026-12-28",
            "client": "Brightside Studio",
            "project": "Website",
            "owner": None,
        },
    ]
    week_tasks = [
        {
            **overdue_tasks[0],
            "id": 7,
            "title": "This week task",
            "due_date": "2026-12-31",
        }
    ]

    def fake_get_json(path, params=None, *, token):
        return task_list(
            overdue_tasks if params["due"] == "overdue" else week_tasks,
            total=210 if params["due"] == "overdue" else 1,
            truncated=params["due"] == "overdue",
        )

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)
    result = await client.get_prompt("daily_standup", {})
    text = result.messages[0].content.text

    assert "Overdue: 210 task(s)." in text
    assert "task list is truncated; showing 2 of 210; owner groups are incomplete" in text
    assert "Aarav Mehta:" in text
    assert "Unassigned:" in text
    assert "#7 This week task" in text


@pytest.mark.anyio
async def test_backend_errors_are_returned_as_tool_errors(client, monkeypatch) -> None:
    def fail_with_api_error(path, params=None, *, token):
        raise ToolError("Unknown client. Valid clients: Brightside Studio")

    monkeypatch.setattr(tracker_api, "get_json", fail_with_api_error)
    result = await client.call_tool("get_overdue_tasks", {"client_name": "Missing"})

    assert result.is_error
    assert "Unknown client. Valid clients: Brightside Studio" in result.content[0].text


@pytest.mark.anyio
async def test_backend_forbidden_returns_readable_tool_error(client, monkeypatch) -> None:
    def fail_forbidden(path, payload, *, token):
        raise ToolError("Admin access required")

    monkeypatch.setattr(tracker_api, "post_json", fail_forbidden)
    result = await client.call_tool(
        "create_task",
        {"project_id": 3, "title": "Denied", "due_date": "2027-01-10"},
    )
    assert result.is_error
    assert "Admin access required" in result.content[0].text


def test_get_json_passes_api_detail_and_uses_key_and_timeout(monkeypatch) -> None:
    captured = {}
    error_body = json.dumps({"detail": "Unknown client. Valid clients: Brightside Studio"}).encode()

    def fail(request, timeout):
        captured["url"] = request.full_url
        captured["authorization"] = request.get_header("Authorization")
        captured["x_api_key"] = request.get_header("X-api-key")
        captured["timeout"] = timeout
        raise HTTPError(request.full_url, 400, "Bad Request", {}, io.BytesIO(error_body))

    monkeypatch.setenv("API_BASE_URL", "http://api.example/")
    monkeypatch.setattr(tracker_api, "urlopen", fail)

    with pytest.raises(ToolError, match="Unknown client. Valid clients: Brightside Studio"):
        tracker_api.get_json("/projects", {"client": "Brightside Studio"}, token=TEST_KEY)

    assert captured == {
        "url": "http://api.example/projects?client=Brightside+Studio",
        "authorization": f"Bearer {TEST_KEY}",
        "x_api_key": None,
        "timeout": 10,
    }


def test_get_json_does_not_retry_timeouts(monkeypatch) -> None:
    attempts = 0

    def timeout(request, timeout):
        nonlocal attempts
        attempts += 1
        raise URLError(TimeoutError("timed out"))

    monkeypatch.setattr(tracker_api, "urlopen", timeout)

    with pytest.raises(ToolError, match="timed out"):
        tracker_api.get_json("/projects", token=TEST_KEY)

    assert attempts == 1


@pytest.mark.parametrize(
    ("request_json", "method", "path"),
    [
        (tracker_api.post_json, "POST", "/tasks"),
        (tracker_api.patch_json, "PATCH", "/tasks/4/status"),
    ],
)
def test_write_requests_use_json_auth_and_timeout(
    monkeypatch,
    request_json,
    method: str,
    path: str,
) -> None:
    captured = {}

    def respond(request, timeout):
        captured["method"] = request.get_method()
        captured["url"] = request.full_url
        captured["authorization"] = request.get_header("Authorization")
        captured["x_api_key"] = request.get_header("X-api-key")
        captured["content_type"] = request.get_header("Content-type")
        captured["body"] = json.loads(request.data)
        captured["timeout"] = timeout
        return io.BytesIO(b'{"task_id":4}')

    monkeypatch.setenv("API_BASE_URL", "http://api.example/")
    monkeypatch.setattr(tracker_api, "urlopen", respond)

    result = request_json(path, {"status": "done"}, token=TEST_KEY)

    assert result == {"task_id": 4}
    assert captured == {
        "method": method,
        "url": f"http://api.example{path}",
        "authorization": f"Bearer {TEST_KEY}",
        "x_api_key": None,
        "content_type": "application/json",
        "body": {"status": "done"},
        "timeout": 10,
    }


def test_delete_json_returns_confirmation_preview(monkeypatch) -> None:
    captured = {}
    preview = {
        "task_id": 4,
        "title": "Homepage copy",
        "client": "Brightside Studio",
        "project": "Website",
        "confirmation_required": True,
        "deleted": False,
    }

    def preview_response(request, timeout):
        captured["method"] = request.get_method()
        captured["url"] = request.full_url
        captured["authorization"] = request.get_header("Authorization")
        captured["timeout"] = timeout
        raise HTTPError(
            request.full_url,
            409,
            "Conflict",
            {},
            io.BytesIO(json.dumps({"detail": preview}).encode()),
        )

    monkeypatch.setenv("API_BASE_URL", "http://api.example/")
    monkeypatch.setattr(tracker_api, "urlopen", preview_response)

    result = tracker_api.delete_json("/tasks/4", {"confirm": "false"}, token=TEST_KEY)

    assert result == preview
    assert captured == {
        "method": "DELETE",
        "url": "http://api.example/tasks/4?confirm=false",
        "authorization": f"Bearer {TEST_KEY}",
        "timeout": 10,
    }


@pytest.mark.parametrize(
    "request_json",
    [tracker_api.post_json, tracker_api.patch_json, tracker_api.delete_json],
)
def test_write_requests_do_not_retry_timeouts(monkeypatch, request_json) -> None:
    attempts = 0

    def timeout(request, timeout):
        nonlocal attempts
        attempts += 1
        raise URLError(TimeoutError("timed out"))

    monkeypatch.setattr(tracker_api, "urlopen", timeout)

    with pytest.raises(ToolError, match="timed out"):
        request_json("/tasks", {"status": "done"}, token=TEST_KEY)

    assert attempts == 1


def test_http_health_open_and_missing_or_invalid_key_returns_401(monkeypatch) -> None:
    def fake_get_json(path, params=None, *, token):
        if path == "/auth/me" and token == "ptm_valid":
            return {
                "id": 1,
                "name": "Aarav Mehta",
                "email": "aarav@e2m.example",
                "role": "ai_engineer",
            }
        raise ToolError("Invalid or revoked MCP key")

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)
    app = server.create_http_app()
    http_client = TestClient(app)

    health = http_client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "service": "project-tracker-mcp"}

    missing = http_client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert missing.status_code == 401

    invalid = http_client.post(
        "/mcp",
        headers={"Authorization": "Bearer ptm_bad"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert invalid.status_code == 401


def test_transport_security_allows_local_and_railway_hosts(monkeypatch) -> None:
    monkeypatch.setenv("MCP_ALLOWED_HOSTS", "custom.example.com")
    monkeypatch.setenv("RAILWAY_PUBLIC_DOMAIN", "mcp-prod.up.railway.app")
    settings = server.build_transport_security()

    assert settings.enable_dns_rebinding_protection is True
    assert "127.0.0.1:*" in settings.allowed_hosts
    assert "localhost:*" in settings.allowed_hosts
    assert "mcp:*" in settings.allowed_hosts
    assert "custom.example.com" in settings.allowed_hosts
    assert "mcp-prod.up.railway.app" in settings.allowed_hosts


@pytest.mark.anyio
async def test_concurrent_two_users_contextvar_isolation(monkeypatch) -> None:
    """Prove per-request BearerAuthMiddleware ContextVar never leaks across concurrent users."""
    monkeypatch.delenv("MCP_PERSONAL_KEY", raising=False)
    observed: list[tuple[str, str]] = []

    def fake_get_json(path, params=None, *, token):
        if path == "/auth/me":
            time.sleep(0.02)
            name = "User One" if token == "ptm_user_one" else "User Two"
            return {"id": 1, "name": name, "email": f"{token}@e2m.example", "role": "ai_intern"}
        if path == "/clients":
            time.sleep(0.03)
            return [{"id": 1, "name": f"Client for {token}"}]
        if path == "/projects":
            return [{"id": 1, "name": "Proj", "client": f"Client for {token}"}]
        return task_list()

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)

    async def inner_app(scope, receive, send):
        token = server._caller_token()
        await anyio.sleep(0.03)
        res = server.clients_resource()
        observed.append((token, res["clients"][0]["name"]))
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    wrapped = server.BearerAuthMiddleware(inner_app)

    async def call_as(token: str):
        scope = {
            "type": "http",
            "path": "/mcp",
            "headers": [(b"authorization", f"Bearer {token}".encode("latin-1"))],
        }

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(_message):
            return None

        await wrapped(scope, receive, send)

    async with anyio.create_task_group() as tg:
        tg.start_soon(call_as, "ptm_user_one")
        tg.start_soon(call_as, "ptm_user_two")
        tg.start_soon(call_as, "ptm_user_one")
        tg.start_soon(call_as, "ptm_user_two")

    assert len(observed) == 4
    for token, client_name in observed:
        assert client_name == f"Client for {token}"
    assert server._request_bearer_token.get() is None
