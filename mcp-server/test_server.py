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
async def test_only_three_read_tools_have_typed_schemas(client) -> None:
    tools = await client.list_tools()
    tool_map = {tool.name: tool.model_dump(by_alias=True) for tool in tools.tools}

    assert set(tool_map) == {"list_projects", "get_overdue_tasks", "search_tasks"}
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
