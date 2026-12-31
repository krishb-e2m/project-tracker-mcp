# Project Tracker in Claude

A client project and task tracker built for account managers, with a Next.js web app, a FastAPI REST API backed by PostgreSQL, and an MCP server so Claude Desktop can query and update tasks through the same business rules.

## Status

- **Current slice:** S16 (`feature/personal-mcp`) — per-user personal MCP keys (hashed, shown once, JWT-only management), removal of the shared `MCP_API_KEY`, remote-ready Streamable HTTP MCP server with per-request Bearer auth and `/health`, `search_tasks` `owner="me"` / `pending_review`, and the **Connect MCP** tab for all roles.

## Screenshot

![Project tracker board showing tasks across all clients](images/board.png)

`images/board.png` shows the current admin Kanban UI, visually checked against the S12 frontend.

## Features

- Admins manage clients, projects, tasks, owners, due dates, statuses, and team access.
- Members see only their assigned tasks and can change only their own task status.
- The Board and My Tasks pages have table and Kanban views, with client/due filters and visible overdue labels.
- Claude Desktop connects to the MCP server, which uses the same REST API as the web app. It provides ten tools, two read-only resources, and two prompts.

## Live URL & Demo Login

- **Live URL:** [https://project-tracker-mcp.vercel.app](https://project-tracker-mcp.vercel.app) (Vercel frontend; the sign-in form loaded during S13 checks, but production login was not tested).
- **Production admin:** `admin@e2m.example`
- **Production member:** `aarav@e2m.example`
- The project owner shares production passwords privately. They are never stored in Git or this README. For local development, use the `SEED_ADMIN_PASSWORD` and `SEED_DEMO_PASSWORD` values from your local environment. Production refuses missing/default seed passwords and refuses an admin password equal to the demo password.

## Run with Docker

From the repository root, no `.env` file is required for local development. On a fresh clone, `docker compose up` builds and starts the frontend, backend, PostgreSQL, and MCP services with local-only defaults. The backend runs Alembic migrations and loads sample data automatically on startup. Demo clients, projects, and tasks are seeded only when there are no clients; later restarts do not restore deleted demo rows, and reseeding does not reactivate deactivated members.

```bash
docker compose up
```

Then open:
- Frontend: http://localhost:3000
- Backend `/health`: http://localhost:8000/health

Use `Ctrl+C` to stop the foreground stack. `docker compose down` stops and removes its containers and network but keeps the PostgreSQL volume; do not add `-v` unless you intend to delete local data. To customize local values, copy `.env.example` to `.env` and edit it.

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
- `API_BASE_URL`
- `MCP_ALLOWED_HOSTS`
- `MCP_PERSONAL_KEY` (optional, local stdio mode only)
- `NEXT_PUBLIC_API_URL`
- `NEXT_PUBLIC_MCP_URL`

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

## Personal MCP keys & remote MCP (S16)

- Every user can generate, copy, regenerate, and revoke one active personal MCP key (`ptm_...`) in the **Connect MCP** tab (JWT login only; a key cannot manage keys or team members).
- Only the SHA-256 hash, short prefix, `created_at`, and `last_used_at` are stored. The plaintext key is shown once.
- The shared `MCP_API_KEY` and `X-API-Key` header have been removed. Every MCP HTTP request requires `Authorization: Bearer <personal-key>`, validated against `GET /auth/me` with no caching or shared state between users.
- The MCP server exposes `GET /health` for Railway, listens on `$PORT`, and restricts `Host` headers using `TransportSecuritySettings` (local Docker hosts + `MCP_ALLOWED_HOSTS` / `RAILWAY_PUBLIC_DOMAIN`).
- `search_tasks` supports `owner_name="me"` and `pending_review=true`.
- Local stdio mode continues to work when `MCP_PERSONAL_KEY` is provided in the environment.

## QA and team UI (S15)

- Table and Kanban both include four statuses: `To do`, `In progress`, `QA`, and `Done`. Status dropdown options and Kanban drag/drop targets come directly from each task's `allowed_statuses` returned by the API; the frontend does not duplicate role/status rules.
- When the API redirects a `Done` selection to `QA`, the UI displays the returned message.
- Admins, AI Engineers, and Associate AI Engineers have a **Review queue** (`GET /tasks?pending_review=true`) with **Approve** (`done`) and **Send back** (`in_progress`) actions.
- Non-admin users see **My tasks** (with the `Owner` column/label so AI Engineers and Associates can tell their own tasks from their juniors').
- Admins can filter the Board and Review queue by team, and set role and team when adding or editing members on the **Team** page. Readable role names (`Admin`, `AI Engineer`, `Associate AI Engineer`, `AI Intern`) replace the old `member` role throughout.

## Teams, roles, and QA workflow (S14)

- Two teams (`Team Alpha` and `Team Beta`), each seeded with one `ai_engineer`, one `associate_ai_engineer`, and one `ai_intern`. Admins have no team (`team_id = null`); all other roles must belong to a team.
- Hierarchy: `admin > ai_engineer > associate_ai_engineer > ai_intern`.
- Task statuses: `todo`, `in_progress`, `qa`, `done`. Past-due `qa` tasks count as overdue.
- Visibility: `admin` (and shared `MCP_API_KEY`) sees all tasks and can filter by `team`. `ai_engineer` sees own plus associates' and interns' in the same team. `associate_ai_engineer` sees own plus interns' in the same team. `ai_intern` sees only own. Unassigned tasks are admin-only.
- Status updates: interns and associates can move their own tasks between `todo`, `in_progress`, and `qa`; choosing `done` redirects to `qa` with a message, and they cannot reopen `done`. AI engineers can set any status on their own tasks. A higher role in the same team can move a junior's `qa` task to `done` or back to `in_progress` only.
- Reassigning a `qa` task resets it to `in_progress`. `GET /tasks` includes `allowed_statuses` per task and supports `pending_review=true` and `team=<name>`.
- Only a logged-in admin JWT may create or update team members (role, team, active state). `GET /teams` lists teams for admin and MCP API key.

## Database Schema

```mermaid
erDiagram
    teams |o--o{ team_members : contains
    clients ||--o{ projects : has
    projects ||--o{ tasks : has
    team_members |o--o{ tasks : owns
    teams {
        int id PK
        text name "unique, case-insensitive"
        timestamptz created_at
    }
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
        int team_id FK "nullable for admin only"
        text name
        text email "unique, case-insensitive"
        text password_hash
        text role "admin | ai_engineer | associate_ai_engineer | ai_intern"
        boolean is_active
    }
    mcp_keys {
        int id PK
        int user_id FK "unique where revoked_at IS NULL"
        text key_prefix
        text key_hash "unique, SHA-256"
        timestamptz created_at
        timestamptz last_used_at
        timestamptz revoked_at
    }
    tasks {
        int id PK
        int project_id FK
        int owner_id FK "nullable = unassigned"
        text title "unique per project, case-insensitive"
        text status "todo | in_progress | qa | done"
        date due_date "required"
        timestamptz created_at
        timestamptz updated_at
    }
```

The approved roadmap is mentor-requested: S8 roles/member management/deletes, S9 admin panel/My Tasks UI, S10 Kanban, S11 MCP extensions, and S12 UI redesign are merged. S13 (`feature/final-release`) is final verification and documentation only.

## Run Tests, Lint, and Build

Start the local stack first; it creates the separate `project_tracker_test` database for backend tests. Never point tests at Railway or another remote database.

```powershell
docker compose up -d --build
docker compose exec -T backend ruff check .
docker compose exec -T backend pytest
```

### Frontend

```powershell
Push-Location frontend
npm.cmd run lint
npm.cmd run build
Pop-Location
```

### MCP server

```powershell
Push-Location mcp-server
python -m pip install -r requirements-dev.txt
python -m ruff check --select E,F,I --line-length 100 .
python -m pytest
Pop-Location
```
