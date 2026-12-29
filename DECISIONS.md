# DECISIONS.md: Project #01, Project tracker in Claude

Status: S2 deployed; S3 task board, S4 create forms, S5 read-only MCP tools, S6 MCP writes, and S7 release checks are merged. The 29 December 2026 demo rehearsal is recorded in section 9.

## 1. What I built (2-3 lines)
The web app lists and creates clients, projects, and tasks. Six MCP tools query projects and tasks and create or update tasks through the backend REST API.
The 29 December 2026 rehearsal confirmed the overdue count against the live board, a task status change after refresh, and all six tools in MCP Inspector.

## 2. Why this approach
Chosen approach:

- Next.js (TypeScript) frontend, FastAPI backend, PostgreSQL, Alembic migrations.
- One service layer in the backend holds all rules (overdue, due this week, name lookup). The web app and Claude both go through it, so their answers match.
- The MCP server is a small Python service (official `mcp` SDK 2.x) that calls the backend REST API. It has no database credentials, so it cannot touch the database directly.
- Docker Compose serves Streamable HTTP on localhost. Claude Desktop starts the same code over stdio with `docker compose exec`. The MCP server is not deployed.

Considered and not picked:

- MCP server importing the service functions: needs database access inside the MCP container and couples it to backend code.
- `mcp-remote` bridge from Claude Desktop to local HTTP: an extra third-party tool.
- Public remote MCP server: a stretch goal.

Screens:

1. **Login**: email and password.
2. **Clients**: list of clients and a create-client form.
3. **Board**: task table for one client or all clients; filters All, Overdue, Due this week; create-project and create-task forms. On "All clients", the project form asks which client to use. "All clients" is there so demo step 2 can be compared on one screen.

Every screen has loading, empty and error states and works on a phone.

## 3. Data model
Implemented.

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
        text name "unique per client"
        timestamptz created_at
    }
    tasks {
        int id PK
        int project_id FK
        int owner_id FK "nullable = unassigned"
        text title "unique per project"
        text status "todo, in_progress, done"
        date due_date "required"
        timestamptz created_at
        timestamptz updated_at
    }
    team_members {
        int id PK
        text name
        text email "unique"
        text password_hash
    }
```

- A task reaches its client through its project, so the client is stored only once.
- Overdue and due this week are calculated, not stored, so they cannot go stale.
- Overdue: due date before today and status not done.
- Due this week: due date in the current Monday to Sunday week and status not done.
- "Today" is calculated in one place, in the `Asia/Kolkata` timezone.

Seed data: 5 clients, 12 projects, 60 tasks. Due dates are relative to the day the seed runs, so some tasks are always overdue. The loader is safe to run twice.

## 4. Where AI is used and how
- S5 and S6 are implemented locally. Claude Desktop chooses among six MCP tools; the MCP server calls the REST API, and backend code applies filters, calculates counts and IST dates, and updates tasks.
- **Tools:** `list_projects`, `get_overdue_tasks`, `search_tasks`, `create_task`, `update_task_status`, and `update_task_due_date`. The update tools return old and new values.
- **Plain code** does all filtering, counting, date rules, and name lookup.
- **Checks:** the SDK generates typed input schemas. Unknown names return an error listing valid names. Tools return small structured results with totals calculated in code.
- The backend makes no AI calls.

## 5. How I handled messy input

- **Missing fields:** create requests reject blank or over-200-character text with a message naming the field. Owner is optional.
- **Duplicates:** case-insensitive database constraints protect client names, project names per client, and task titles per project; conflicts return HTTP 409, including concurrent creates. Member email is also unique.
- **Unknown client or owner:** clear error with valid names; nothing is created.
- **Bad files:** not applicable, as the project has no file upload.
- **Timeouts:** MCP REST calls wait 10 seconds, then return a readable error. Requests are not retried, including writes.

## 6. Architecture and deployment

- Docker Compose services: `frontend`, `backend`, `db`, and `mcp`. `backend` builds from the repo root using `backend/Dockerfile` so it includes both `backend/migrations/` and root `seed/`, and runs `alembic upgrade head && python -m seed.load_seed` on startup.
- Vercel: frontend. Railway: backend and PostgreSQL.
- Live frontend: https://project-tracker-mcp.vercel.app. The sign-in page loaded during the S7 review; production credentials are shared privately.
- The local MCP server can point at the local or the Railway backend through `API_BASE_URL`.
- S5 read tools: `list_projects`, `get_overdue_tasks`, and `search_tasks`. S6 write tools: `create_task`, `update_task_status`, and `update_task_due_date`; they call `POST /tasks` and the two protected task PATCH endpoints. MCP remains local and is not deployed.
- Auth: email and password give a token (JWT) for the web app; the MCP server sends an API key. `/health` and login are open.
- Added to the common repo structure: `mcp-server/` with its own Dockerfile.
- The MCP HTTP endpoint is bound to localhost. Claude Desktop launches the same server code over stdio; the Inspector connects over Streamable HTTP.

## 7. Cost and limits
Estimate, not measured.

- The app itself makes no paid AI calls.
- One question in Claude: about 6,000 input and 400 output tokens, roughly $0.02 at Claude Sonnet 5.6 API prices ($2 / $10 per million tokens). On a Claude app plan it counts against usage limits instead.
- Likely to break first: long task lists. Results are capped at 50 and say when they are cut off.

## 8. What I skipped and what I'd add next
Skipped (stretch goals or not required): remote MCP, weekly summary prompt, editing or deleting clients and projects, team member management, roles, live auto-refresh, embeddings (so no pgvector).

What I'd add next: change task status from the web app.

## 9. Demo steps and what happened in each
Rehearsed on 29 December 2026.

1. **Board:** Shown on the live web app.
2. **Overdue:** Asked Claude, "What's overdue across all clients?" Claude answered 15, matching the board's Overdue total.
3. **Mark a task done:** Claude marked #21, "Test license upload on Android" (Northwind Logistics), done; the live board showed it after a refresh.
4. **MCP Inspector:** The local Compose service over Streamable HTTP listed all six tools.

Extra: Asked Claude, "Move the homepage task to Friday." Claude moved #1 from 26 December 2026 to 1 January 2027.
