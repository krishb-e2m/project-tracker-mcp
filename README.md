# Project Tracker in Claude

A client project and task tracker built for software teams and account managers, with a Next.js + shadcn/ui web app, a FastAPI REST API backed by PostgreSQL, and a Streamable HTTP / stdio MCP server so Claude Desktop can query and update tasks through the same backend business rules.

## Status

- **Current slice:** S18 (`feature/s18-release`) — final release audit, fresh-clone check, permissions check, documentation alignment, and CI verification.
- **Merged on `main`:** S0–S16 plus PR #21 (`feature/redesign-frontend`, monochromatic shadcn/ui + Tailwind CSS v4 + light/dark themes).

## Screenshot

![Project tracker board showing tasks across all clients](images/board.png)

> **Note:** `images/board.png` is from the earlier S12 UI and should be replaced after visually reviewing the redesigned frontend. Suggested screenshots to take:
> 1. **Admin Projects & Board** (Kanban view, light theme) at `1280px` width — replace `images/board.png`.
> 2. **Optional:** Admin **Dashboard** (dark theme) and **Connect MCP** tab, plus a `360px` phone view of **My tasks**.

## Features

- **Dashboard (all roles):** Live counts, grayscale Recharts bar charts (tasks by status and by client), project progress bars, and upcoming/overdue table derived from existing API endpoints.
- **Clients & Projects (admin):** Create, search, and confirmed-delete clients and projects (child counts shown before permanent deletion).
- **Board & My Tasks (all roles):** Table and `@dnd-kit` Kanban views across four statuses (`To do`, `In progress`, `QA`, `Done`), due filters (`All`, `Overdue`, `This week`), search, overdue labels, and task detail dialogs.
- **Review queue (admin, AI Engineer, Associate AI Engineer):** Lists QA tasks awaiting approval with **Approve** (`done`) and **Send back** (`in_progress`) actions.
- **Team & Admin (admin):** Search members, add accounts, change role or team, deactivate/reactivate accounts (JWT login only).
- **Connect MCP (all roles):** Generate, copy once, regenerate, and revoke a personal MCP key (`ptm_...`), plus setup instructions for Claude custom connectors and Windows `mcp-remote`.
- **Themes:** Light (default) and Dark monochromatic themes (`next-themes`, persisted, zero-flash).
- **MCP Server:** Ten typed tools, two read-only resources, and two prompts calling the REST API with per-request Bearer auth (never direct database access).

## Live URLs & Demo Logins

- **Web app (Vercel):** https://project-tracker-mcp.vercel.app
- **Remote MCP server (Railway):** *Not yet deployed / verified in this repo.* Once deployed, set `NEXT_PUBLIC_MCP_URL` in Vercel to `https://<your-railway-mcp-host>/mcp`.
- **Production passwords:** Shared privately by the project owner. Never stored in Git or this README.
- **Local defaults (no `.env` required):** `SEED_ADMIN_PASSWORD=admin-password-local`, `SEED_DEMO_PASSWORD=demo-password-local`. Production startup refuses missing or default `JWT_SECRET`, `SEED_DEMO_PASSWORD`, and `SEED_ADMIN_PASSWORD` (and refuses admin password equal to demo password).

| Role | Team | Email |
|---|---|---|
| Admin | None (`team_id = null`) | `admin@e2m.example` |
| AI Engineer | Team Alpha | `aarav@e2m.example` |
| Associate AI Engineer | Team Alpha | `priya@e2m.example` |
| AI Intern | Team Alpha | `rohan@e2m.example` |
| AI Engineer | Team Beta | `sneha@e2m.example` |
| Associate AI Engineer | Team Beta | `vikram@e2m.example` |
| AI Intern | Team Beta | `meera@e2m.example` |

## Roles, Teams, and QA Rules

- **Teams:** `Team Alpha` and `Team Beta`. Every non-admin user belongs to exactly one team; admins have no team.
- **Hierarchy:** `admin > ai_engineer > associate_ai_engineer > ai_intern`.
- **Statuses:** `todo`, `in_progress`, `qa`, `done`. Past-due `qa` tasks count as **overdue**.
- **Visibility:**
  - **Admin:** All tasks, optional `team` filter, unassigned tasks.
  - **AI Engineer:** Own tasks plus associates' and interns' tasks in the same team.
  - **Associate AI Engineer:** Own tasks plus interns' tasks in the same team.
  - **AI Intern:** Own tasks only.
- **Status & QA approval:**
  - Interns and associates move their own tasks between `todo`, `in_progress`, and `qa`. Selecting `done` redirects the task to `qa` and returns a notice message; they cannot reopen `done`.
  - AI Engineers may set any status on their own tasks.
  - A higher role in the same team may move a junior's `qa` task to `done` (**Approve**) or back to `in_progress` (**Send back**). No other changes to juniors' tasks.
  - Unassigned tasks are admin-only. Reassigning a `qa` task resets it to `in_progress`.
  - Every `GET /tasks` item includes `allowed_statuses` computed by the backend service layer; the UI never duplicates permission logic.
- **Account & key management:** Only a logged-in admin **JWT** can create or update team members. Only a logged-in user **JWT** can view, generate, regenerate, or revoke their personal MCP key. Personal keys cannot manage keys or team members.
- **Inactive accounts:** Deactivation immediately invalidates existing JWTs and personal MCP keys and blocks new task assignments.

## Run with Docker

From the repository root, no `.env` file is required for local development. `docker compose up` starts PostgreSQL 17, FastAPI backend, Streamable HTTP MCP server, and Next.js frontend with local-only defaults. Alembic migrations (`0001`–`0004`) and idempotent seeding run automatically on backend startup.

```bash
docker compose up -d --build
```

- Frontend: http://localhost:3000
- Backend `/health`: http://localhost:8000/health
- MCP `/health`: http://localhost:8001/health
- MCP Streamable HTTP endpoint: http://localhost:8001/mcp (bound to `127.0.0.1`)

Stop containers without removing local data using `docker compose down`. Do **not** pass `-v` unless you want to wipe the PostgreSQL volume. Reseeding never restores deleted demo records or reactivates deactivated members.

## Deployment Notes (Vercel + Railway)

- **Frontend (Vercel):** Set `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_MCP_URL` (build-time).
- **Backend (Railway):** Root Directory `/` (repo root), `RAILWAY_DOCKERFILE_PATH=backend/Dockerfile`, plus `DATABASE_URL`, `FRONTEND_ORIGIN`, `JWT_SECRET`, `SEED_DEMO_PASSWORD`, `SEED_ADMIN_PASSWORD`. Runs `alembic upgrade head && python -m seed.load_seed` before Uvicorn on `$PORT`.
- **MCP Server (Railway, third service):** `mcp-server/Dockerfile`, `API_BASE_URL` pointing to the Railway backend, `MCP_ALLOWED_HOSTS` (if using a custom domain; `RAILWAY_PUBLIC_DOMAIN` is added automatically). Listens on `$PORT` and serves `GET /health` and `POST /mcp`.

## Environment Variables

Names only (see `.env.example` for local defaults). The old shared `MCP_API_KEY` has been removed.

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
- `MCP_PERSONAL_KEY` *(optional, local stdio mode only)*
- `NEXT_PUBLIC_API_URL`
- `NEXT_PUBLIC_MCP_URL`

## Connect MCP & Personal Keys

Every user generates one active personal MCP key (`ptm_...`) in the **Connect MCP** tab. Only its SHA-256 hash, short prefix, `created_at`, and `last_used_at` are stored; the plaintext key is shown once. Regenerating immediately revokes the previous key.

Every HTTP request to `/mcp` requires `Authorization: Bearer <personal-key>`, validated against `GET /auth/me` with no caching or shared user state. Missing, invalid, revoked, or inactive-user keys return `401`.

### Option 1: Claude custom connector (recommended)
1. Open Claude Desktop → **Settings** → **Connectors** → **Add custom connector**.
2. Paste your MCP server URL (`http://localhost:8001/mcp` locally or `https://<your-railway-mcp-host>/mcp` when deployed).
3. Add request header **Authorization** with value `Bearer YOUR_PERSONAL_KEY`.
4. Save and restart Claude Desktop if prompted.

### Option 2: Windows fallback (`mcp-remote`)
Add to `%APPDATA%\Claude\claude_desktop_config.json` (keep no space around the colon in `Authorization:${AUTH_HEADER}`):

```json
{
  "mcpServers": {
    "project-tracker": {
      "command": "npx.cmd",
      "args": [
        "-y",
        "mcp-remote",
        "http://localhost:8001/mcp",
        "--header",
        "Authorization:${AUTH_HEADER}"
      ],
      "env": {
        "AUTH_HEADER": "Bearer YOUR_PERSONAL_KEY"
      }
    }
  }
}
```

### Option 3: Local stdio mode
Pass your personal key via `MCP_PERSONAL_KEY` (never print to stdout in stdio mode):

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
        "MCP_PERSONAL_KEY=YOUR_PERSONAL_KEY",
        "mcp",
        "python",
        "server.py"
      ]
    }
  }
}
```

### MCP Inspector
```powershell
$env:MCP_INSPECTOR_SECRET_STORE = "memory"
npx.cmd -y @modelcontextprotocol/inspector --server-url http://localhost:8001/mcp --transport http
```
Add header `Authorization: Bearer YOUR_PERSONAL_KEY`, then inspect **Tools** (10), **Resources** (2), and **Prompts** (2).

## MCP Tools, Resources, and Prompts

All calls go through the REST API (`API_BASE_URL`, 10s timeout, no automatic retry on writes).

### Tools (10)
| Tool | Purpose |
|---|---|
| `list_projects` | List projects with ids and clients (`GET /projects`) |
| `get_overdue_tasks` | Overdue tasks for one client or all clients (`GET /tasks?due=overdue`) |
| `search_tasks` | Search by words, client, `owner_name` (`"me"` supported), `status` (`todo`, `in_progress`, `qa`, `done`), `due` (`overdue`, `this_week`), or `pending_review=true` |
| `create_task` | Create a task in a project (`POST /tasks`, admin key only) |
| `update_task_status` | Update status; returns QA redirect notice when applicable (`PATCH /tasks/{id}/status`) |
| `update_task_due_date` | Move a task due date (`PATCH /tasks/{id}/due-date`, admin key only) |
| `update_task_owner` | Assign or unassign active team member (`PATCH /tasks/{id}/owner`, admin key only) |
| `delete_task` | Preview (`confirm=false`, default) then delete (`confirm=true`) |
| `delete_project` | Preview with task count (`confirm=false`) then delete (`confirm=true`) |
| `delete_client` | Preview with project/task counts (`confirm=false`) then delete (`confirm=true`) |

Delete tools are annotated destructive and default to `confirm=false`, which never deletes even for empty records. No team-member or key-management tools are exposed.

### Resources (2, read-only JSON)
- `tracker://clients` — clients and their projects (no task data).
- `tracker://team` — team members with role, active state, and open/overdue counts (never password hashes; marks truncated lists and sets incomplete counts to `null`).

### Prompts (2)
- `weekly_client_summary(client_name)` — overdue tasks, open tasks due this week, and done tasks whose due date falls in this calendar week (explicitly notes completion dates are not stored).
- `daily_standup` — overdue and due-this-week tasks grouped by owner, including unassigned.

## Database Schema

```mermaid
erDiagram
    teams |o--o{ team_members : contains
    clients ||--o{ projects : has
    projects ||--o{ tasks : has
    team_members |o--o{ tasks : owns
    team_members ||--o{ mcp_keys : owns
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

## Run Tests, Lint, and Build

Backend tests inside Docker use a separate local `project_tracker_test` database and refuse non-local databases.

```powershell
# Backend
docker compose exec -T backend ruff check .
docker compose exec -T backend pytest

# Frontend
Push-Location frontend
npm.cmd run lint
npm.cmd run build
Pop-Location

# MCP server
Push-Location mcp-server
python -m pip install -r requirements-dev.txt
python -m ruff check --select E,F,I --line-length 100 .
python -m pytest
Pop-Location
```

Frontend currently has lint, TypeScript type-checking (during `next build`), and production build checks; no separate unit/E2E test suite is configured.
