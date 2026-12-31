import argparse
import os
from collections import Counter, defaultdict
from contextvars import ContextVar
from datetime import date
from typing import Annotated, Literal

import anyio
import uvicorn
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field, ValidationError
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

import tracker_api

mcp = MCPServer("Project Tracker")
PROMPT_TASK_LIMIT = "50"

# Used ONLY for static resources (mcp 2.4.1 forbids Context injection on static resources).
# Scoped strictly per async HTTP request via set()/reset() in BearerAuthMiddleware.
_request_bearer_token: ContextVar[str | None] = ContextVar("request_bearer_token", default=None)

RoleLiteral = Literal["admin", "ai_engineer", "associate_ai_engineer", "ai_intern"]
StatusLiteral = Literal["todo", "in_progress", "qa", "done"]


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
    status: StatusLiteral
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
    old_status: StatusLiteral
    new_status: StatusLiteral
    redirected_to_qa: bool = False
    message: str | None = None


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


class CurrentUserSummary(BaseModel):
    id: int
    name: str
    email: str
    role: RoleLiteral


class TeamMemberSummary(BaseModel):
    id: int
    name: str
    email: str
    role: RoleLiteral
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
    role: RoleLiteral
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


def _extract_bearer_token(header_value: str | None) -> str | None:
    if not header_value:
        return None
    scheme, _, token = header_value.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def _caller_token(ctx: Context | None = None) -> str:
    """Extract the caller's personal MCP key strictly from the current request."""
    headers = ctx.headers if ctx is not None else None
    if headers is not None:
        auth_value = None
        for key, value in headers.items():
            if key.lower() == "authorization":
                auth_value = value
                break
        token = _extract_bearer_token(auth_value)
        if not token:
            raise ToolError("Unauthorized: missing or invalid Authorization Bearer header.")
        return token

    # Static resources in HTTP mode read the per-request ContextVar set by BearerAuthMiddleware.
    scoped_token = _request_bearer_token.get()
    if scoped_token:
        return scoped_token

    # Stdio mode only: read personal key from environment.
    env_key = os.environ.get("MCP_PERSONAL_KEY", "").strip()
    if not env_key:
        raise ToolError(
            "MCP_PERSONAL_KEY is required in stdio mode. Generate one in the Connect MCP tab."
        )
    return env_key


def _current_user(token: str) -> CurrentUserSummary:
    payload = tracker_api.get_json("/auth/me", token=token)
    try:
        return CurrentUserSummary.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid user data") from exc


def _task_list(params: dict[str, str], *, token: str) -> TaskListResponse:
    payload = tracker_api.get_json("/tasks", params, token=token)
    try:
        return TaskListResponse.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid task data") from exc


def _client_records(*, token: str) -> list[ClientSummary]:
    payload = tracker_api.get_json("/clients", token=token)
    if not isinstance(payload, list):
        raise ToolError("Tracker API returned invalid client data")
    try:
        return [ClientSummary.model_validate(item) for item in payload]
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid client data") from exc


def _team_members(*, token: str) -> list[TeamMemberSummary]:
    payload = tracker_api.get_json("/team-members", token=token)
    if not isinstance(payload, list):
        raise ToolError("Tracker API returned invalid team data")
    try:
        return [TeamMemberSummary.model_validate(item) for item in payload]
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid team data") from exc


def _client_by_name(client_name: str, *, token: str) -> ClientSummary:
    cleaned_name = client_name.strip()
    clients = _client_records(token=token)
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
    ctx: Context,
    client_name: Annotated[
        str | None,
        Field(description="Optional client name to filter projects."),
    ] = None,
) -> ProjectListResult:
    """Use when: finding a project or its id. Returns: project ids, names, clients, and a total."""
    token = _caller_token(ctx)
    params = {"client": client_name} if client_name is not None else None
    payload = tracker_api.get_json("/projects", params, token=token)
    if not isinstance(payload, list):
        raise ToolError("Tracker API returned invalid project data")
    try:
        projects = [ProjectSummary.model_validate(item) for item in payload]
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid project data") from exc
    return ProjectListResult(total=len(projects), projects=projects)


@mcp.tool()
def get_overdue_tasks(
    ctx: Context,
    client_name: Annotated[
        str | None,
        Field(description="Optional client name; omit it to search all clients."),
    ] = None,
) -> OverdueTasksResult:
    """Use when: answering any overdue question for one client or all clients.

    Returns: today's date, total overdue count, counts per client, truncation status,
    and overdue tasks with their ids.
    """
    token = _caller_token(ctx)
    params = {"due": "overdue"}
    if client_name is not None:
        params["client"] = client_name
    result = _task_list(params, token=token)
    return OverdueTasksResult(
        today=result.today,
        total=result.total,
        counts_per_client=result.counts_per_client,
        truncated=result.truncated,
        tasks=result.items,
    )


@mcp.tool()
def search_tasks(
    ctx: Context,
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
        Field(description="Optional owner name, or 'me' for the signed-in user's tasks."),
    ] = None,
    status: Annotated[
        StatusLiteral | None,
        Field(description="Optional task status filter."),
    ] = None,
    due: Annotated[
        Literal["overdue", "this_week"] | None,
        Field(description="Optional due-date filter."),
    ] = None,
    pending_review: Annotated[
        bool,
        Field(description="When true, return only QA tasks waiting for your review."),
    ] = False,
) -> SearchTasksResult:
    """Use when: finding tasks by words, client, owner ('me' supported), status, due period,
    or your pending QA review queue.

    Returns: the total count, truncation status, and matching tasks with ids.
    If several tasks match and the user wants to change one, ask which task they mean.
    """
    token = _caller_token(ctx)
    resolved_owner = owner_name
    if owner_name is not None and owner_name.strip().casefold() == "me":
        resolved_owner = _current_user(token).name

    params = {
        key: value
        for key, value in {
            "search": query,
            "client": client_name,
            "owner": resolved_owner,
            "status": status,
            "due": due,
        }.items()
        if value is not None
    }
    if pending_review:
        params["pending_review"] = "true"
    result = _task_list(params, token=token)
    return SearchTasksResult(
        total=result.total,
        truncated=result.truncated,
        tasks=result.items,
    )


@mcp.tool()
def create_task(
    ctx: Context,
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
    token = _caller_token(ctx)
    payload = tracker_api.post_json(
        "/tasks",
        {
            "project_id": project_id,
            "title": title,
            "due_date": due_date.isoformat(),
            "owner": owner_name,
        },
        token=token,
    )
    try:
        return TaskSummary.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid task data") from exc


@mcp.tool()
def update_task_status(
    ctx: Context,
    task_id: int,
    status: StatusLiteral,
) -> TaskStatusUpdateResult:
    """Use when: changing a task to todo, in progress, qa, or done; search_tasks finds its id.

    Returns: the task id, old status, new status, and any QA redirect notice.
    """
    token = _caller_token(ctx)
    payload = tracker_api.patch_json(
        f"/tasks/{task_id}/status",
        {"status": status},
        token=token,
    )
    try:
        return TaskStatusUpdateResult.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid task status data") from exc


@mcp.tool()
def update_task_due_date(
    ctx: Context, task_id: int, due_date: date
) -> TaskDueDateUpdateResult:
    """Use when: moving a task to a new calendar date; search_tasks finds its id.

    Returns: the task id, old due date, and new due date.
    """
    token = _caller_token(ctx)
    payload = tracker_api.patch_json(
        f"/tasks/{task_id}/due-date",
        {"due_date": due_date.isoformat()},
        token=token,
    )
    try:
        return TaskDueDateUpdateResult.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid task due-date data") from exc


@mcp.tool()
def update_task_owner(
    ctx: Context,
    task_id: int,
    owner_name: Annotated[
        str | None,
        Field(description="Active team member name, or null to unassign the task."),
    ],
) -> TaskOwnerUpdateResult:
    """Use when: assigning or unassigning a task; search_tasks finds its id.

    Returns: the task id, old and new owner ids, and old and new owner names.
    """
    token = _caller_token(ctx)
    members = _team_members(token=token)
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
        token=token,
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
def delete_task(ctx: Context, task_id: int, confirm: bool = False) -> DeleteTaskResult:
    """Use when: deleting a task.

    First call with confirm=false. Show the returned preview to the user and wait for a clear
    yes before calling again with confirm=true.

    Returns: whether the task was deleted and its id, title, client, and project.
    """
    token = _caller_token(ctx)
    payload = tracker_api.delete_json(
        f"/tasks/{task_id}",
        {"confirm": str(confirm).lower()},
        token=token,
    )
    try:
        return DeleteTaskResult.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid task deletion data") from exc


@mcp.tool(annotations=DESTRUCTIVE_TOOL_ANNOTATIONS)
def delete_project(
    ctx: Context, project_id: int, confirm: bool = False
) -> DeleteProjectResult:
    """Use when: deleting a project and its tasks.

    First call with confirm=false. Show the returned preview and child task count to the user,
    then wait for a clear yes before calling again with confirm=true.

    Returns: whether the project was deleted, its client, and the number of tasks affected.
    """
    token = _caller_token(ctx)
    payload = tracker_api.delete_json(
        f"/projects/{project_id}",
        {"confirm": str(confirm).lower()},
        token=token,
    )
    try:
        return DeleteProjectResult.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid project deletion data") from exc


@mcp.tool(annotations=DESTRUCTIVE_TOOL_ANNOTATIONS)
def delete_client(
    ctx: Context, client_name: str, confirm: bool = False
) -> DeleteClientResult:
    """Use when: deleting a client and all its projects and tasks.

    First call with confirm=false. Show the returned preview and project and task counts to the
    user, then wait for a clear yes before calling again with confirm=true.

    Returns: whether the client was deleted and the number of projects and tasks affected.
    """
    token = _caller_token(ctx)
    client = _client_by_name(client_name, token=token)
    payload = tracker_api.delete_json(
        f"/clients/{client.id}",
        {"confirm": str(confirm).lower()},
        token=token,
    )
    try:
        return DeleteClientResult.model_validate(payload)
    except ValidationError as exc:
        raise ToolError("Tracker API returned invalid client deletion data") from exc


@mcp.resource("tracker://clients", mime_type="application/json")
def clients_resource() -> dict[str, object]:
    """Read-only clients and their projects, without task data."""
    token = _caller_token()
    clients = _client_records(token=token)
    payload = tracker_api.get_json("/projects", token=token)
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
    token = _caller_token()
    members = _team_members(token=token)
    all_tasks = _task_list({"limit": "200"}, token=token)
    overdue_tasks = _task_list({"due": "overdue", "limit": "200"}, token=token)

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
def weekly_client_summary(client_name: str, ctx: Context) -> str:
    """Summarize a client's overdue, due-this-week, and done tasks due this week."""
    token = _caller_token(ctx)
    try:
        client = _client_by_name(client_name, token=token)
    except ToolError as exc:
        return str(exc)
    overdue = _task_list(
        {"client": client.name, "due": "overdue", "limit": PROMPT_TASK_LIMIT},
        token=token,
    )
    due_this_week = _task_list(
        {"client": client.name, "due": "this_week", "limit": PROMPT_TASK_LIMIT},
        token=token,
    )
    done_due_this_week = _task_list(
        {
            "client": client.name,
            "status": "done",
            "due": "calendar_week",
            "limit": PROMPT_TASK_LIMIT,
        },
        token=token,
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
def daily_standup(ctx: Context) -> str:
    """Summarize overdue and due-this-week tasks grouped by owner, including unassigned tasks."""
    token = _caller_token(ctx)
    overdue = _task_list({"due": "overdue", "limit": PROMPT_TASK_LIMIT}, token=token)
    due_this_week = _task_list({"due": "this_week", "limit": PROMPT_TASK_LIMIT}, token=token)
    lines = [
        f"Daily standup. Today (IST), supplied by the tracker API: {overdue.today}.",
        *_render_grouped_section("Overdue", overdue),
        *_render_grouped_section("Due this week", due_this_week),
    ]
    return "\n".join(lines)


def build_transport_security() -> TransportSecuritySettings:
    """Allow local Docker hosts plus explicitly configured Railway/public hosts."""
    allowed_hosts = ["127.0.0.1:*", "localhost:*", "mcp:*", "[::1]:*"]
    extra_hosts = os.environ.get("MCP_ALLOWED_HOSTS", "")
    for item in extra_hosts.split(","):
        cleaned = item.strip()
        if cleaned:
            allowed_hosts.append(cleaned)
            if ":" not in cleaned:
                allowed_hosts.append(f"{cleaned}:*")

    railway_domain = os.environ.get("RAILWAY_PUBLIC_DOMAIN", "").strip()
    if railway_domain:
        allowed_hosts.append(railway_domain)
        allowed_hosts.append(f"{railway_domain}:*")

    # Preserve order while deduplicating
    deduped_hosts = list(dict.fromkeys(allowed_hosts))
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=deduped_hosts,
    )


class BearerAuthMiddleware:
    """Require and validate Authorization: Bearer <personal-key> on non-health HTTP routes."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("path") == "/health":
            await self.app(scope, receive, send)
            return

        auth_header = None
        for name, value in scope.get("headers", []):
            if name.lower() == b"authorization":
                auth_header = value.decode("latin-1")
                break

        token = _extract_bearer_token(auth_header)
        if not token:
            response = JSONResponse(
                {"detail": "Missing or invalid Authorization Bearer header"},
                status_code=401,
            )
            await response(scope, receive, send)
            return

        try:
            await anyio.to_thread.run_sync(lambda: _current_user(token))
        except ToolError as exc:
            response = JSONResponse({"detail": str(exc)}, status_code=401)
            await response(scope, receive, send)
            return

        reset_token = _request_bearer_token.set(token)
        try:
            await self.app(scope, receive, send)
        finally:
            _request_bearer_token.reset(reset_token)


def create_http_app() -> Starlette:
    """Create the remote Streamable HTTP ASGI app with /health and per-request auth."""

    async def health(_request):
        return JSONResponse({"status": "ok", "service": "project-tracker-mcp"})

    mcp_asgi = mcp.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        transport_security=build_transport_security(),
        host="0.0.0.0",
    )

    starlette_app = Starlette(
        routes=[
            Route("/health", health, methods=["GET"]),
            Mount("/", app=mcp_asgi),
        ],
        lifespan=mcp_asgi.router.lifespan_context,
    )
    starlette_app.add_middleware(BearerAuthMiddleware)
    return starlette_app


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
        port = int(os.environ.get("PORT", "8000"))
        uvicorn.run(create_http_app(), host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
