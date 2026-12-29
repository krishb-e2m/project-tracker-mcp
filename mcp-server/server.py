import argparse
from datetime import date
from typing import Annotated, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field, ValidationError

import tracker_api

mcp = MCPServer("Project Tracker")


class ProjectSummary(BaseModel):
    id: int
    name: str
    client: str


class ProjectListResult(BaseModel):
    total: int
    projects: list[ProjectSummary]


class TaskSummary(BaseModel):
    id: int
    title: str
    status: Literal["todo", "in_progress", "done"]
    due_date: str
    client: str
    project: str
    owner: str | None


class TaskListResponse(BaseModel):
    items: list[TaskSummary]
    total: int
    truncated: bool
    today: str
    counts_per_client: dict[str, int]


class OverdueTasksResult(BaseModel):
    today: str
    total: int
    counts_per_client: dict[str, int]
    truncated: bool
    tasks: list[TaskSummary]


class SearchTasksResult(BaseModel):
    total: int
    truncated: bool
    tasks: list[TaskSummary]


class TaskStatusUpdateResult(BaseModel):
    task_id: int
    old_status: Literal["todo", "in_progress", "done"]
    new_status: Literal["todo", "in_progress", "done"]


class TaskDueDateUpdateResult(BaseModel):
    task_id: int
    old_due_date: date
    new_due_date: date


def _task_list(params: dict[str, str]) -> TaskListResponse:
    payload = tracker_api.get_json("/tasks", params)
    try:
        return TaskListResponse.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid task data") from exc


@mcp.tool()
def list_projects(
    client_name: Annotated[
        str | None,
        Field(description="Optional client name to filter projects."),
    ] = None,
) -> ProjectListResult:
    """Use when: finding a project or its id. Returns: project ids, names, clients, and a total."""
    params = {"client": client_name} if client_name is not None else None
    payload = tracker_api.get_json("/projects", params)
    if not isinstance(payload, list):
        raise ToolError("Tracker API returned invalid project data")
    try:
        projects = [ProjectSummary.model_validate(item) for item in payload]
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid project data") from exc
    return ProjectListResult(total=len(projects), projects=projects)


@mcp.tool()
def get_overdue_tasks(
    client_name: Annotated[
        str | None,
        Field(description="Optional client name; omit it to search all clients."),
    ] = None,
) -> OverdueTasksResult:
    """Use when: answering any overdue question for one client or all clients.

    Returns: today's date, total overdue count, counts per client, truncation status,
    and overdue tasks with their ids.
    """
    params = {"due": "overdue"}
    if client_name is not None:
        params["client"] = client_name
    result = _task_list(params)
    return OverdueTasksResult(
        today=result.today,
        total=result.total,
        counts_per_client=result.counts_per_client,
        truncated=result.truncated,
        tasks=result.items,
    )


@mcp.tool()
def search_tasks(
    query: Annotated[
        str | None,
        Field(description="Optional words to search in task titles."),
    ] = None,
    client_name: Annotated[
        str | None,
        Field(description="Optional client name to filter tasks."),
    ] = None,
    owner_name: Annotated[
        str | None,
        Field(description="Optional owner name to filter tasks."),
    ] = None,
    status: Annotated[
        Literal["todo", "in_progress", "done"] | None,
        Field(description="Optional task status filter."),
    ] = None,
    due: Annotated[
        Literal["overdue", "this_week"] | None,
        Field(description="Optional due-date filter."),
    ] = None,
) -> SearchTasksResult:
    """Use when: finding tasks by words, client, owner, status, or due period.

    Returns: the total count, truncation status, and matching tasks with ids.
    If several tasks match and the user wants to change one, ask which task they mean.
    """
    params = {
        key: value
        for key, value in {
            "search": query,
            "client": client_name,
            "owner": owner_name,
            "status": status,
            "due": due,
        }.items()
        if value is not None
    }
    result = _task_list(params)
    return SearchTasksResult(
        total=result.total,
        truncated=result.truncated,
        tasks=result.items,
    )


@mcp.tool()
def create_task(
    project_id: int,
    title: str,
    due_date: date,
    owner_name: Annotated[
        str | None,
        Field(description="Optional team member name to assign as owner."),
    ] = None,
) -> TaskSummary:
    """Use when: creating a task in a known project; find its id with list_projects first.

    Returns: the created task id, title, status, due date, client, project, and owner.
    """
    payload = tracker_api.post_json(
        "/tasks",
        {
            "project_id": project_id,
            "title": title,
            "due_date": due_date.isoformat(),
            "owner": owner_name,
        },
    )
    try:
        return TaskSummary.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid task data") from exc


@mcp.tool()
def update_task_status(
    task_id: int,
    status: Literal["todo", "in_progress", "done"],
) -> TaskStatusUpdateResult:
    """Use when: changing a task to todo, in progress, or done; search_tasks finds its id.

    Returns: the task id, old status, and new status.
    """
    payload = tracker_api.patch_json(f"/tasks/{task_id}/status", {"status": status})
    try:
        return TaskStatusUpdateResult.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid task status data") from exc


@mcp.tool()
def update_task_due_date(task_id: int, due_date: date) -> TaskDueDateUpdateResult:
    """Use when: moving a task to a new calendar date; search_tasks finds its id.

    Returns: the task id, old due date, and new due date.
    """
    payload = tracker_api.patch_json(
        f"/tasks/{task_id}/due-date",
        {"due_date": due_date.isoformat()},
    )
    try:
        return TaskDueDateUpdateResult.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid task due-date data") from exc


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http"),
        default="stdio",
    )
    args = parser.parse_args()
    if args.transport == "stdio":
        mcp.run()
    else:
        mcp.run(transport="streamable-http", host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
