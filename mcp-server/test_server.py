import io
import json
from urllib.error import HTTPError, URLError

import pytest
from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError

import server
import tracker_api


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def client():
    async with Client(server.mcp, raise_exceptions=True) as connected_client:
        yield connected_client


def task_list() -> dict:
    return {
        "items": [
            {
                "id": 4,
                "title": "Homepage copy",
                "status": "todo",
                "due_date": "2026-12-28",
                "client": "Brightside Studio",
                "project": "Website",
                "owner": "Aarav Mehta",
            }
        ],
        "total": 1,
        "counts_per_client": {"Brightside Studio": 1},
        "truncated": False,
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
    }
    assert '"todo"' in json.dumps(search_schema["properties"]["status"])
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


@pytest.mark.anyio
async def test_list_projects_returns_project_ids_and_client_filter(client, monkeypatch) -> None:
    calls = []

    def fake_get_json(path, params=None):
        calls.append((path, params))
        return [
            {"id": 3, "name": "Website", "client": "Brightside Studio", "created_at": "ignored"}
        ]

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)
    result = await client.call_tool("list_projects", {"client_name": "Brightside Studio"})

    assert calls == [("/projects", {"client": "Brightside Studio"})]
    assert result.structured_content == {
        "total": 1,
        "projects": [{"id": 3, "name": "Website", "client": "Brightside Studio"}],
    }


@pytest.mark.anyio
async def test_get_overdue_tasks_returns_counts_and_tasks(client, monkeypatch) -> None:
    calls = []

    def fake_get_json(path, params=None):
        calls.append((path, params))
        return task_list()

    monkeypatch.setattr(tracker_api, "get_json", fake_get_json)
    result = await client.call_tool("get_overdue_tasks", {})

    assert calls == [("/tasks", {"due": "overdue"})]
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

    def fake_get_json(path, params=None):
        calls.append((path, params))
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
        )
    ]
    assert result.structured_content == {
        "total": 1,
        "truncated": False,
        "tasks": task_list()["items"],
    }


@pytest.mark.anyio
async def test_create_task_maps_owner_and_returns_created_task(client, monkeypatch) -> None:
    calls = []

    def fake_post_json(path, payload):
        calls.append((path, payload))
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

    def fake_patch_json(path, payload):
        calls.append((path, payload))
        if path.endswith("/status"):
            return {"task_id": 4, "old_status": "todo", "new_status": "done"}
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
        ("/tasks/4/status", {"status": "done"}),
        ("/tasks/4/due-date", {"due_date": "2027-01-12"}),
    ]
    assert status_result.structured_content == {
        "task_id": 4,
        "old_status": "todo",
        "new_status": "done",
    }
    assert due_date_result.structured_content == {
        "task_id": 4,
        "old_due_date": "2027-01-10",
        "new_due_date": "2027-01-12",
    }


@pytest.mark.anyio
async def test_backend_errors_are_returned_as_tool_errors(client, monkeypatch) -> None:
    def fail_with_api_error(path, params=None):
        raise ToolError("Unknown client. Valid clients: Brightside Studio")

    monkeypatch.setattr(tracker_api, "get_json", fail_with_api_error)
    result = await client.call_tool("get_overdue_tasks", {"client_name": "Missing"})

    assert result.is_error
    assert "Unknown client. Valid clients: Brightside Studio" in result.content[0].text


def test_get_json_passes_api_detail_and_uses_key_and_timeout(monkeypatch) -> None:
    captured = {}
    error_body = json.dumps({"detail": "Unknown client. Valid clients: Brightside Studio"}).encode()

    def fail(request, timeout):
        captured["url"] = request.full_url
        captured["api_key"] = request.get_header("X-api-key")
        captured["timeout"] = timeout
        raise HTTPError(request.full_url, 400, "Bad Request", {}, io.BytesIO(error_body))

    monkeypatch.setenv("API_BASE_URL", "http://api.example/")
    monkeypatch.setenv("MCP_API_KEY", "test-key")
    monkeypatch.setattr(tracker_api, "urlopen", fail)

    with pytest.raises(ToolError, match="Unknown client. Valid clients: Brightside Studio"):
        tracker_api.get_json("/projects", {"client": "Brightside Studio"})

    assert captured == {
        "url": "http://api.example/projects?client=Brightside+Studio",
        "api_key": "test-key",
        "timeout": 10,
    }


def test_get_json_does_not_retry_timeouts(monkeypatch) -> None:
    attempts = 0

    def timeout(request, timeout):
        nonlocal attempts
        attempts += 1
        raise URLError(TimeoutError("timed out"))

    monkeypatch.setenv("MCP_API_KEY", "test-key")
    monkeypatch.setattr(tracker_api, "urlopen", timeout)

    with pytest.raises(ToolError, match="timed out"):
        tracker_api.get_json("/projects")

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
        captured["api_key"] = request.get_header("X-api-key")
        captured["content_type"] = request.get_header("Content-type")
        captured["body"] = json.loads(request.data)
        captured["timeout"] = timeout
        return io.BytesIO(b'{"task_id":4}')

    monkeypatch.setenv("API_BASE_URL", "http://api.example/")
    monkeypatch.setenv("MCP_API_KEY", "test-key")
    monkeypatch.setattr(tracker_api, "urlopen", respond)

    result = request_json(path, {"status": "done"})

    assert result == {"task_id": 4}
    assert captured == {
        "method": method,
        "url": f"http://api.example{path}",
        "api_key": "test-key",
        "content_type": "application/json",
        "body": {"status": "done"},
        "timeout": 10,
    }


@pytest.mark.parametrize("request_json", [tracker_api.post_json, tracker_api.patch_json])
def test_write_requests_do_not_retry_timeouts(monkeypatch, request_json) -> None:
    attempts = 0

    def timeout(request, timeout):
        nonlocal attempts
        attempts += 1
        raise URLError(TimeoutError("timed out"))

    monkeypatch.setenv("MCP_API_KEY", "test-key")
    monkeypatch.setattr(tracker_api, "urlopen", timeout)

    with pytest.raises(ToolError, match="timed out"):
        request_json("/tasks", {"status": "done"})

    assert attempts == 1
