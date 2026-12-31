import argparse
from collections import Counter, defaultdict
from datetime import date
from typing import Annotated, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field, ValidationError

import tracker_api

mcp = MCPServer("Project Tracker")
PROMPT_TASK_LIMIT = "50"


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
    status: Literal["todo", "in_progress", "qa", "done"]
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
    old_status: Literal["todo", "in_progress", "qa", "done"]
    new_status: Literal["todo", "in_progress", "qa", "done"]


class TaskDueDateUpdateResult(BaseModel):
    task_id: int
    old_due_date: date
    new_due_date: date


class TaskOwnerUpdateResult(BaseModel):
    task_id: int
    old_owner_id: int | None
    new_owner_id: int | None
    old_owner: str | None
    new_owner: str | None


class ClientSummary(BaseModel):
    id: int
    name: str


class TeamMemberSummary(BaseModel):
    id: int
    name: str
    email: str
    role: Literal["admin", "ai_engineer", "associate_ai_engineer", "ai_intern"]
    is_active: bool


class ResourceProject(BaseModel):
    id: int
    name: str


class ClientWithProjects(BaseModel):
    id: int
    name: str
    projects: list[ResourceProject]


class TeamMemberResource(BaseModel):
    id: int
    name: str
    email: str
    role: Literal["admin", "ai_engineer", "associate_ai_engineer", "ai_intern"]
    is_active: bool
    open_task_count: int | None
    overdue_task_count: int | None


class DeleteTaskResult(BaseModel):
    task_id: int
    title: str
    client: str
    project: str
    confirmation_required: bool
    deleted: bool


class DeleteProjectResult(BaseModel):
    project_id: int
    name: str
    client: str
    tasks: int
    confirmation_required: bool
    deleted: bool


class DeleteClientResult(BaseModel):
    client_id: int
    name: str
    projects: int
    tasks: int
    confirmation_required: bool
    deleted: bool


DESTRUCTIVE_TOOL_ANNOTATIONS = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=True,
    idempotent_hint=False,
    open_world_hint=False,
)


def _task_list(params: dict[str, str]) -> TaskListResponse:
    payload = tracker_api.get_json("/tasks", params)
    try:
        return TaskListResponse.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid task data") from exc


def _client_records() -> list[ClientSummary]:
    payload = tracker_api.get_json("/clients")
    if not isinstance(payload, list):
        raise ToolError("Tracker API returned invalid client data")
    try:
        return [ClientSummary.model_validate(item) for item in payload]
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid client data") from exc


def _team_members() -> list[TeamMemberSummary]:
    payload = tracker_api.get_json("/team-members")
    if not isinstance(payload, list):
        raise ToolError("Tracker API returned invalid team data")
    try:
        return [TeamMemberSummary.model_validate(item) for item in payload]
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid team data") from exc


def _client_by_name(client_name: str) -> ClientSummary:
    cleaned_name = client_name.strip()
    clients = _client_records()
    matches = [client for client in clients if client.name.casefold() == cleaned_name.casefold()]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise ToolError(f"Several clients match '{cleaned_name}'. Use a more specific name.")
    valid_names = ", ".join(sorted(client.name for client in clients))
    raise ToolError(f"Unknown client '{cleaned_name}'. Valid clients: {valid_names}")


def _task_line(task: TaskSummary) -> str:
    owner = task.owner or "Unassigned"
    return (
        f"- #{task.id} {task.title} | {task.status} | due {task.due_date} | "
        f"{task.client} / {task.project} | owner: {owner}"
    )


def _render_task_section(label: str, result: TaskListResponse) -> list[str]:
    lines = [f"{label}: {result.total} task(s)."]
    if result.truncated:
        lines.append(
            f"The task list is truncated; showing {len(result.items)} of {result.total}."
        )
    if not result.items:
        lines.append("- None")
    else:
        lines.extend(_task_line(task) for task in result.items)
    return lines


def _render_grouped_section(label: str, result: TaskListResponse) -> list[str]:
    lines = [f"{label}: {result.total} task(s)."]
    if result.truncated:
        lines.append(
            f"The task list is truncated; showing {len(result.items)} of {result.total}; "
            "owner groups are incomplete."
        )
    if not result.items:
        lines.append("- None")
        return lines

    grouped: dict[str, list[TaskSummary]] = defaultdict(list)
    for task in result.items:
        grouped[task.owner or "Unassigned"].append(task)
    for owner in sorted(grouped, key=str.casefold):
        lines.append(f"{owner}:")
        lines.extend(f"  {_task_line(task)}" for task in grouped[owner])
    return lines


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
        Literal["todo", "in_progress", "qa", "done"] | None,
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
    status: Literal["todo", "in_progress", "qa", "done"],
) -> TaskStatusUpdateResult:
    """Use when: changing a task to todo, in progress, qa, or done; search_tasks finds its id.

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


@mcp.tool()
def update_task_owner(
    task_id: int,
    owner_name: Annotated[
        str | None,
        Field(description="Active team member name, or null to unassign the task."),
    ],
) -> TaskOwnerUpdateResult:
    """Use when: assigning or unassigning a task; search_tasks finds its id.

    Returns: the task id, old and new owner ids, and old and new owner names.
    """
    members = _team_members()
    owner_id = None
    new_owner = None
    if owner_name is not None:
        cleaned_name = owner_name.strip()
        active_members = [member for member in members if member.is_active]
        matches = [
            member
            for member in active_members
            if member.name.casefold() == cleaned_name.casefold()
        ]
        if not matches:
            valid_names = ", ".join(sorted(member.name for member in active_members))
            raise ToolError(
                f"Unknown or inactive owner '{cleaned_name}'. "
                f"Valid active owners: {valid_names}"
            )
        if len(matches) > 1:
            raise ToolError(f"Several active team members are named '{cleaned_name}'.")
        owner_id = matches[0].id
        new_owner = matches[0].name

    payload = tracker_api.patch_json(
        f"/tasks/{task_id}/owner",
        {"owner_id": owner_id},
    )
    try:
        result = TaskOwnerUpdateResult.model_validate(
            {
                **payload,
                "old_owner": next(
                    (member.name for member in members if member.id == payload["old_owner_id"]),
                    None,
                ),
                "new_owner": new_owner,
            }
        )
    except (TypeError, KeyError, ValidationError) as exc:
        raise ToolError("Tracker API returned invalid task owner data") from exc
    return result


@mcp.tool(annotations=DESTRUCTIVE_TOOL_ANNOTATIONS)
def delete_task(task_id: int, confirm: bool = False) -> DeleteTaskResult:
    """Use when: deleting a task.

    First call with confirm=false. Show the returned preview to the user and wait for a clear
    yes before calling again with confirm=true.

    Returns: whether the task was deleted and its id, title, client, and project.
    """
    payload = tracker_api.delete_json(
        f"/tasks/{task_id}",
        {"confirm": str(confirm).lower()},
    )
    try:
        return DeleteTaskResult.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid task deletion data") from exc


@mcp.tool(annotations=DESTRUCTIVE_TOOL_ANNOTATIONS)
def delete_project(project_id: int, confirm: bool = False) -> DeleteProjectResult:
    """Use when: deleting a project and its tasks.

    First call with confirm=false. Show the returned preview and child task count to the user,
    then wait for a clear yes before calling again with confirm=true.

    Returns: whether the project was deleted, its client, and the number of tasks affected.
    """
    payload = tracker_api.delete_json(
        f"/projects/{project_id}",
        {"confirm": str(confirm).lower()},
    )
    try:
        return DeleteProjectResult.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid project deletion data") from exc


@mcp.tool(annotations=DESTRUCTIVE_TOOL_ANNOTATIONS)
def delete_client(client_name: str, confirm: bool = False) -> DeleteClientResult:
    """Use when: deleting a client and all its projects and tasks.

    First call with confirm=false. Show the returned preview and project and task counts to the
    user, then wait for a clear yes before calling again with confirm=true.

    Returns: whether the client was deleted and the number of projects and tasks affected.
    """
    client = _client_by_name(client_name)
    payload = tracker_api.delete_json(
        f"/clients/{client.id}",
        {"confirm": str(confirm).lower()},
    )
    try:
        return DeleteClientResult.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid client deletion data") from exc


@mcp.resource("tracker://clients", mime_type="application/json")
def clients_resource() -> dict[str, object]:
    """Read-only clients and their projects, without task data."""
    clients = _client_records()
    payload = tracker_api.get_json("/projects")
    if not isinstance(payload, list):
        raise ToolError("Tracker API returned invalid project data")
    try:
        projects = [ProjectSummary.model_validate(item) for item in payload]
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid project data") from exc

    projects_by_client: dict[str, list[ResourceProject]] = defaultdict(list)
    for project in projects:
        projects_by_client[project.client.casefold()].append(
            ResourceProject(id=project.id, name=project.name)
        )
    result = [
        ClientWithProjects(
            id=client.id,
            name=client.name,
            projects=projects_by_client[client.name.casefold()],
        ).model_dump(mode="json")
        for client in clients
    ]
    return {"clients": result}


@mcp.resource("tracker://team", mime_type="application/json")
def team_resource() -> dict[str, object]:
    """Read-only team members with active state and complete open and overdue task counts."""
    members = _team_members()
    all_tasks = _task_list({"limit": "200"})
    overdue_tasks = _task_list({"due": "overdue", "limit": "200"})

    duplicate_names = {
        name
        for name, count in Counter(member.name.casefold() for member in members).items()
        if count > 1
    }

    def counts_by_owner(tasks: list[TaskSummary]) -> dict[str, int]:
        counts: dict[str, int] = Counter()
        for task in tasks:
            if task.owner is not None:
                counts[task.owner.casefold()] += 1
        return counts

    open_counts = counts_by_owner(
        [task for task in all_tasks.items if task.status in {"todo", "in_progress", "qa"}]
    )
    overdue_counts = counts_by_owner(overdue_tasks.items)
    member_results = []
    for member in members:
        key = member.name.casefold()
        ambiguous = key in duplicate_names
        member_results.append(
            TeamMemberResource(
                id=member.id,
                name=member.name,
                email=member.email,
                role=member.role,
                is_active=member.is_active,
                open_task_count=(
                    None if all_tasks.truncated or ambiguous else open_counts.get(key, 0)
                ),
                overdue_task_count=(
                    None if overdue_tasks.truncated or ambiguous else overdue_counts.get(key, 0)
                ),
            ).model_dump(mode="json")
        )
    return {
        "today": all_tasks.today,
        "open_task_counts_truncated": all_tasks.truncated,
        "overdue_task_counts_truncated": overdue_tasks.truncated,
        "ambiguous_owner_names": sorted(
            {
                member.name
                for member in members
                if member.name.casefold() in duplicate_names
            }
        ),
        "members": member_results,
    }


@mcp.prompt()
def weekly_client_summary(client_name: str) -> str:
    """Summarize a client's overdue, due-this-week, and done tasks due this week."""
    try:
        client = _client_by_name(client_name)
    except ToolError as exc:
        return str(exc)
    overdue = _task_list(
        {"client": client.name, "due": "overdue", "limit": PROMPT_TASK_LIMIT}
    )
    due_this_week = _task_list(
        {"client": client.name, "due": "this_week", "limit": PROMPT_TASK_LIMIT}
    )
    done_due_this_week = _task_list(
        {
            "client": client.name,
            "status": "done",
            "due": "calendar_week",
            "limit": PROMPT_TASK_LIMIT,
        }
    )
    lines = [
        f"Weekly summary for {client.name}. Today (IST), supplied by the tracker API: "
        f"{overdue.today}.",
        *_render_task_section("Overdue", overdue),
        *_render_task_section("Due this week", due_this_week),
        *_render_task_section(
            "Done tasks due this week (completion dates are not stored; these are due dates, "
            "not completion dates)",
            done_due_this_week,
        ),
    ]
    return "\n".join(lines)


@mcp.prompt()
def daily_standup() -> str:
    """Summarize overdue and due-this-week tasks grouped by owner, including unassigned tasks."""
    overdue = _task_list({"due": "overdue", "limit": PROMPT_TASK_LIMIT})
    due_this_week = _task_list({"due": "this_week", "limit": PROMPT_TASK_LIMIT})
    lines = [
        f"Daily standup. Today (IST), supplied by the tracker API: {overdue.today}.",
        *_render_grouped_section("Overdue", overdue),
        *_render_grouped_section("Due this week", due_this_week),
    ]
    return "\n".join(lines)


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
