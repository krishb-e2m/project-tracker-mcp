# Project Tracker in Claude

A client project and task tracker built for account managers, with a Next.js web app, a FastAPI REST API backed by PostgreSQL, and an MCP server so Claude Desktop can query and update tasks through the same business rules.

## Status

- **Current slice:** S6 (`feature/mcp-write`) — Adds MCP task creation and task status/due-date updates through the protected REST API. S5 read tools, the S3 board, and S4 create forms remain available.

## Screenshot

_Pending final UI screenshot (S7)._

## Live URL & Demo Login

- **Live URL:** _S0/S1 deployed on Railway + Vercel (add your live URL here)._
- **Demo login:** Email `aarav@e2m.example`. Locally the password defaults to `SEED_DEMO_PASSWORD` in `.env.example`; the production password is shared privately.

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
- `JWT_SECRET`
- `JWT_EXPIRE_MINUTES`
- `MCP_API_KEY`
- `API_BASE_URL`
- `NEXT_PUBLIC_API_URL`

## MCP Tools (local)

Docker Compose runs the MCP server over Streamable HTTP at `http://localhost:8001/mcp`, bound to localhost. It calls the backend using `API_BASE_URL` and `MCP_API_KEY`; it never accesses the database directly.

The read tools are `list_projects`, `get_overdue_tasks`, and `search_tasks`. The write tools are `create_task`, `update_task_status`, and `update_task_due_date`. Updates return the task id and old and new values. These tools use `POST /tasks`, `PATCH /tasks/{id}/status`, and `PATCH /tasks/{id}/due-date`; calls have a 10-second timeout and writes are not retried.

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

### MCP Inspector

1. Start the services: `docker compose up -d --build`.
2. In PowerShell, run:

   ```powershell
   $env:MCP_INSPECTOR_SECRET_STORE = "memory"
   npx.cmd -y @modelcontextprotocol/inspector --server-url http://localhost:8001/mcp --transport http
   ```

3. In the Inspector, connect to the server.
4. Open **Tools** to inspect and call the six read and write tools.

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

## Run Tests & Lint

### Backend (requires PostgreSQL)

```bash
docker compose exec backend ruff check .
docker compose exec backend pytest
```

### Frontend

```bash
cd frontend
npm run lint
npm run build
```

### MCP server

```bash
cd mcp-server
python -m pip install -r requirements-dev.txt
ruff check --select E,F,I --line-length 100 .
pytest
```
