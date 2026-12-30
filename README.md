# Project Tracker in Claude

A client project and task tracker built for account managers, with a Next.js web app, a FastAPI REST API backed by PostgreSQL, and an MCP server so Claude Desktop can query and update tasks through the same business rules.

## Status

- **Current slice:** S12 (`feature/ui-redesign`) — visual and usability redesign of the existing frontend. S8-S11 are merged into `main`; the remaining roadmap is documented in [AGENTS.md](./AGENTS.md).

## Screenshot

![Project tracker board showing tasks across all clients](images/board.png)

## Live URL & Demo Login

- **Live URL:** [https://project-tracker-mcp.vercel.app](https://project-tracker-mcp.vercel.app) (Vercel frontend; sign-in page checked).
- **Demo login:** Email `aarav@e2m.example`. Request the production password privately from the project owner; it is not stored in this repository. For local development, the seed password defaults to `SEED_DEMO_PASSWORD` in `.env.example`.
- **Local admin login:** Email `admin@e2m.example`; use the local `SEED_ADMIN_PASSWORD` value. Production requires a distinct, non-default value.

## Run with Docker

From the repository root (works on a fresh clone with safe local defaults; runs Alembic migrations and loads seed data automatically on backend startup):

```bash
docker compose up --build
```

Then open:
- Frontend: http://localhost:3000
- Backend `/health`: http://localhost:8000/health

## Deployment Notes (Railway)

- Because `seed/` lives at the repository root alongside `backend/`, set the Railway backend service **Root Directory** to `/` (repo root) and **Dockerfile Path** to `backend/Dockerfile`.
- `backend/Dockerfile` copies both `backend/` and `seed/` and runs `alembic upgrade head && python -m seed.load_seed` before starting Uvicorn on `$PORT`.

## Environment Variables

Names only (see `.env.example` for local defaults):

- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `POSTGRES_DB`
- `DATABASE_URL`
- `PORT`
- `FRONTEND_ORIGIN`
- `SEED_DEMO_PASSWORD`
- `SEED_ADMIN_PASSWORD`
- `JWT_SECRET`
- `JWT_EXPIRE_MINUTES`
- `MCP_API_KEY`
- `API_BASE_URL`
- `NEXT_PUBLIC_API_URL`

## MCP Tools (local)

Docker Compose runs the MCP server over Streamable HTTP at `http://localhost:8001/mcp`, bound to localhost. It calls the backend using `API_BASE_URL` and `MCP_API_KEY`; it never accesses the database directly.

The six existing tools remain: `list_projects`, `get_overdue_tasks`, `search_tasks`, `create_task`, `update_task_status`, and `update_task_due_date`. S11 adds `update_task_owner`, `delete_task`, `delete_project`, and `delete_client`. Owner updates resolve active member names using the team API and can use `null` to unassign.
Team-member creation and activation remain admin-login-only; no MCP member-management tools are exposed.

Every delete tool defaults to `confirm=false`; this returns a preview and never deletes, even when the target has no children. Delete descriptions require showing the preview and waiting for a clear yes before calling again with `confirm=true`. The SDK marks delete tools as destructive. Delete calls and other writes are not automatically retried.

The read-only JSON resources are `tracker://clients` (clients and their projects) and `tracker://team` (members, active state, open-task and overdue counts). Resource counts use complete API task lists; when lists are truncated, affected counts are null and the resource flags truncation. Password data is never included.

The `weekly_client_summary(client_name)` prompt includes overdue tasks, open tasks due this week, and done tasks whose due date is this week. It never describes those done tasks as completed this week because completion dates are not stored. `daily_standup` groups overdue and due-this-week tasks by owner, including unassigned tasks. Prompts use backend totals and explicitly flag truncated task lists. The backend's `calendar_week` task filter includes done tasks for the weekly prompt; the backend remains the source of date rules.

## Roles and team access (S8)

S8 is a mentor-requested backend change; it does not add or change frontend or MCP behavior. Admins and the MCP API key can use the client, project, and task endpoints. Members can list only their own tasks (including correctly scoped counts) and change only those tasks' statuses. Role and active status are read from PostgreSQL on every JWT-authenticated request, so deactivation invalidates existing tokens. The API key can list team members but only an admin JWT can create, activate, or deactivate a member.

Admins and the API key can assign or unassign tasks and delete tasks, projects, and clients. Deleting a project or client with child records requires `confirm=true`; otherwise the API returns HTTP 409 with the counts and deletes nothing. Assignments to inactive members are rejected. `/auth/me` returns the signed-in user's id, name, email, and current role.

## Role-based UI (S9)

After login and on refresh, the app reads `/auth/me` and shows the appropriate screens. Members get only their own tasks, with All, Overdue, and Due this week filters and a status selector. Admins get the Clients and Board screens, task status/due-date/owner controls, confirmed task/project/client deletion, and a Team page for adding, deactivating, and reactivating members. The seeded admin is never offered a deactivation action. A 401 returns the user to sign-in; permission errors are shown in the page.

## Kanban view (S10)

The admin Board and member My Tasks page offer Table and Kanban views; Table is the default. Kanban has To do, In progress, and Done columns with counts for the displayed tasks. Cards show title, client, project, owner, and due date. Overdue status is determined using the API's `today` value and marked with a visible Overdue label. Drag cards between columns to update status, or use the card's status dropdown for keyboard and phone use. Both views share the existing filters. Overdue and Due this week exclude completed tasks, and the Kanban view explains why the Done column is empty in those filters. Members continue to see and update only their own tasks. No database changes are needed.

## UI redesign (S12)

The frontend uses a spacious light theme with solid surfaces, role-aware desktop navigation, and compact phone navigation. Existing login, Clients, Board, My Tasks, Team, forms, task actions, and delete confirmations retain their behavior and permissions. Task tables and Kanban scroll within their own containers on narrow screens, so the page itself does not scroll sideways.

The redesign uses plain CSS and Next's built-in font loader for Inter and JetBrains Mono; it adds no UI library or npm dependency. Focus indicators, labeled controls, text labels for statuses and overdue tasks, reduced-motion support, and clear loading, empty, and error states are part of the shared design.

### Claude Desktop on Windows

Start the services with `docker compose up -d --build`, then add this entry to `%APPDATA%\Claude\claude_desktop_config.json`. Replace the project path if the repository is elsewhere:

```json
{
  "mcpServers": {
    "project-tracker": {
      "command": "docker",
      "args": [
        "compose",
        "--project-directory",
        "C:\\path\\to\\project-tracker",
        "exec",
        "-T",
        "mcp",
        "python",
        "server.py"
      ]
    }
  }
}
```

Fully quit and reopen Claude Desktop after saving the configuration.

To use the local MCP server with the Railway backend instead of the local API, start the Compose services with `docker compose up -d --build mcp`. Replace the two placeholders below with the Railway backend URL and API key from the project owner. Keep the production key in the local Claude Desktop config only; do not commit it or put it in this README.

```json
{
  "mcpServers": {
    "project-tracker": {
      "command": "docker",
      "args": [
        "compose",
        "--project-directory",
        "C:\\path\\to\\project-tracker",
        "exec",
        "-T",
        "-e",
        "API_BASE_URL=https://<your-railway-backend-host>",
        "-e",
        "MCP_API_KEY=<your-mcp-api-key>",
        "mcp",
        "python",
        "server.py"
      ]
    }
  }
}
```

The `exec -e` values override the MCP container's local defaults for this Claude Desktop process. Fully quit and reopen Claude Desktop after saving the configuration.

### MCP Inspector

1. Start the services: `docker compose up -d --build`.
2. In PowerShell, run:

   ```powershell
   $env:MCP_INSPECTOR_SECRET_STORE = "memory"
   npx.cmd -y @modelcontextprotocol/inspector --server-url http://localhost:8001/mcp --transport http
   ```

3. In the Inspector, connect to the server.
4. Use **Tools** to inspect all ten tools. Try a delete with `confirm=false` first; it must return a preview without deleting. The preview includes child counts for project/client deletes.
5. Use **Resources** to read `tracker://clients` and `tracker://team`.
6. Use **Prompts** to render `weekly_client_summary` with a client name and `daily_standup` without arguments.

In Claude Desktop, restart the app after adding the server config above. Use the server's resource picker to read `tracker://clients` or `tracker://team`, and the prompt picker to render `weekly_client_summary` or `daily_standup`. To exercise a delete, ask Claude to preview it first; inspect the target and child counts, then give a clear yes before it is allowed to call the tool with `confirm=true`.

## Database Schema

```mermaid
erDiagram
    clients ||--o{ projects : has
    projects ||--o{ tasks : has
    team_members |o--o{ tasks : owns
    clients {
        int id PK
        text name "unique, case-insensitive"
        timestamptz created_at
    }
    projects {
        int id PK
        int client_id FK
        text name "unique per client, case-insensitive"
        timestamptz created_at
    }
    team_members {
        int id PK
        text name
        text email "unique, case-insensitive"
        text password_hash
        text role "admin | member"
        boolean is_active
    }
    tasks {
        int id PK
        int project_id FK
        int owner_id FK "nullable = unassigned"
        text title "unique per project, case-insensitive"
        text status "todo | in_progress | done"
        date due_date "required"
        timestamptz created_at
        timestamptz updated_at
    }
```

The approved roadmap is mentor-requested: S8 role-based backend, S9 admin panel/My Tasks UI, S10 Kanban, and S11 MCP tools/resources/prompts are merged; S12 UI redesign is the current slice; S13 release.

## Run Tests & Lint

### Backend (requires PostgreSQL)

```bash
docker compose exec -T backend ruff check .
docker compose exec -T backend pytest
```

### Frontend

```bash
cd frontend
npm.cmd run lint
npm.cmd run build
```

### MCP server

```bash
cd mcp-server
python -m pip install -r requirements-dev.txt
ruff check --select E,F,I --line-length 100 .
pytest
```
