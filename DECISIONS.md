# DECISIONS.md: Project #01, Project tracker in Claude

Status: S0-S11 are merged into `main` and v1.0 is tagged. S12 (`feature/ui-redesign`) is the current mentor-requested slice, branched from updated `main`. The 29 December 2026 demo rehearsal is recorded in section 9.

## 1. What I built (2-3 lines)
The web app lists and creates clients, projects, and tasks. Six MCP tools query projects and tasks and create or update tasks through the backend REST API.
The 29 December 2026 rehearsal confirmed the overdue count against the live board, a task status change after refresh, and all six tools in MCP Inspector.

S8 adds mentor-requested admin/member roles, task ownership access rules, team-member activation, and confirmed deletion endpoints. It does not add UI or change MCP behavior.
S9 adds role-aware screens: members see and update the status of their own tasks; admins manage clients, projects, tasks, and team members through the web app.
S10 adds a Kanban view to the admin Board and member My Tasks page, with native drag-and-drop status changes and a status dropdown fallback. It does not change the API or database.
S11 is a mentor-requested MCP extension: it retains the six existing tools, adds owner assignment and confirmed deletion tools, two read-only JSON resources, and two prompts. The MCP server continues to use the REST API only.
S12 is a mentor-requested visual redesign of the existing frontend. It keeps role permissions, actions, API calls, data, and MCP behavior unchanged.

## 2. Why this approach
Chosen approach:

- Next.js (TypeScript) frontend, FastAPI backend, PostgreSQL, Alembic migrations.
- One service layer in the backend holds all rules (overdue, due this week, name lookup). The web app and Claude both go through it, so their answers match.
- The MCP server is a small Python service (official `mcp` SDK 2.x) that calls the backend REST API. It has no database credentials, so it cannot touch the database directly.
- Docker Compose serves Streamable HTTP on localhost. Claude Desktop starts the same code over stdio with `docker compose exec`. The MCP server is not deployed.
- S12 uses a spacious, light, solid-surface dashboard with one cobalt accent, a 4px-based spacing scale, and Inter/JetBrains Mono through Next's built-in font loader. Plain CSS is used without new npm dependencies or UI libraries. Desktop navigation moves to a role-aware sidebar; phone navigation stays compact and role-aware.
- S12 keeps tables and Kanban scrolling contained, adds explicit overdue text in task tables, and improves focus visibility, reduced-motion handling, and delete-dialog keyboard focus without changing task or membership behavior.

Considered and not picked:

- MCP server importing the service functions: needs database access inside the MCP container and couples it to backend code.
- `mcp-remote` bridge from Claude Desktop to local HTTP: an extra third-party tool.
- Public remote MCP server: a stretch goal.

Screens:

1. **Login**: email and password.
2. **Clients**: list of clients and a create-client form.
3. **Board**: task table or Kanban for one client or all clients; filters All, Overdue, Due this week; create-project and create-task forms. On "All clients", the project form asks which client to use. "All clients" is there so demo step 2 can be compared on one screen.
4. **My Tasks**: members see only their assigned tasks and can change status; due filters are All, Overdue, and Due this week. They can use either the table or Kanban view.
5. **Team**: admins list, add, deactivate, and reactivate members. The admin account has no deactivate control.

Every screen has loading, empty and error states and works on a phone.
S12 retains these screens and states with a shared visual system; admin and member navigation remain separate.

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
        text role "admin | member"
        boolean is_active
    }
```

- A task reaches its client through its project, so the client is stored only once.
- Overdue and due this week are calculated, not stored, so they cannot go stale.
- Overdue: due date before today and status not done.
- Due this week: due date in the current Monday to Sunday week and status not done.
- "Today" is calculated in one place, in the `Asia/Kolkata` timezone.

Seed data: 5 clients, 12 projects, 60 tasks. Due dates are relative to the day the seed runs, so some tasks are always overdue. The loader is safe to run twice.

## 4. Where AI is used and how
- S5, S6, and S11 are implemented locally. Claude Desktop chooses among ten MCP tools; the MCP server calls the REST API, and backend code applies filters, calculates counts and IST dates, and updates tasks.
- **Tools:** the original six (`list_projects`, `get_overdue_tasks`, `search_tasks`, `create_task`, `update_task_status`, and `update_task_due_date`) plus `update_task_owner`, `delete_task`, `delete_project`, and `delete_client`.
- Owner assignment resolves an active team-member name to the ID expected by the API. `null` unassigns. The response includes old and new IDs and names.
- All deletes default to `confirm=false`, which returns a preview and never deletes, including for empty records. Descriptions tell Claude to show the preview and wait for a clear yes before calling with `confirm=true`; the SDK marks these tools destructive. Writes are not retried.
- **Resources:** `tracker://clients` returns clients with projects; `tracker://team` returns members with active state and open/overdue counts, never password hashes. Counts are calculated only from complete task lists; truncated result sets mark the affected counts unavailable.
- **Prompts:** `weekly_client_summary(client_name)` includes overdue, due-this-week, and done tasks due this week. It does not claim that done tasks were completed this week because completion dates are not stored. `daily_standup` groups overdue and due-this-week tasks by owner, including unassigned. Prompts use API totals and identify truncated lists.
- **Plain code** does all filtering, counting, date rules, and name lookup.
- **Checks:** the SDK generates typed input schemas and destructive hints. Unknown names return an error listing valid names. Tools and prompts return small structured results; task totals come from the backend, and truncated lists are identified.
- The backend makes no AI calls.

## 5. How I handled messy input

- **Missing fields:** create requests reject blank or over-200-character text with a message naming the field. New team-member passwords must be at least 8 characters. Owner is optional.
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
- Auth: email and password give a token (JWT) for the web app; the MCP server sends an API key. `/health` and login are open. S8 checks a user's current role and active status from PostgreSQL for each JWT-authenticated request. The seeded admin uses `admin@e2m.example` and `SEED_ADMIN_PASSWORD`; production refuses a missing/default value or a password matching `SEED_DEMO_PASSWORD`.
- S8 permissions: admins and the API key have the existing client/project/task permissions; members list only their tasks and can change only their own task status. Only an admin JWT can create, activate, or deactivate accounts; the API key may still list team members. Inactive members cannot log in, their old tokens stop working, and they cannot be newly assigned tasks.
- S8 deletion endpoints require `confirm=true` to delete a project or client with children. A missing confirmation returns HTTP 409 with child counts and leaves the database unchanged. Confirmed deletes use one database transaction.
- Added to the common repo structure: `mcp-server/` with its own Dockerfile.
- The MCP HTTP endpoint is bound to localhost. Claude Desktop launches the same server code over stdio; the Inspector connects over Streamable HTTP.
- S11's REST API support keeps date-window rules in the service: `GET /tasks?due=calendar_week` includes done tasks as well as open tasks for the weekly summary. `DELETE /tasks/{id}`, `/projects/{id}`, and `/clients/{id}` with `confirm=false` return previews without deleting; confirmed requests delete in one transaction. The web app explicitly confirms its task delete after the S11 API default changed to require confirmation.

## 7. Cost and limits
Estimate, not measured.

- The app itself makes no paid AI calls.
- One question in Claude: about 6,000 input and 400 output tokens, roughly $0.02 at Claude Sonnet 5.6 API prices ($2 / $10 per million tokens). On a Claude app plan it counts against usage limits instead.
- Likely to break first: long task lists. Results are capped at 50 and say when they are cut off.

## 8. What I skipped and what I'd add next
Skipped (stretch goals or not required): remote MCP, live auto-refresh, embeddings (so no pgvector).

Mentor-requested roadmap (approved): S8 backend roles, S9 admin panel/My Tasks UI, S10 Kanban, and S11 MCP tools/resources/prompts are merged; S12 UI redesign is the current slice; S13 release. S11 does not include adding or deactivating team members.

What I'd add next: none beyond the approved roadmap.

## 9. Demo steps and what happened in each
Rehearsed on 29 December 2026.

1. **Board:** Shown on the live web app.
2. **Overdue:** Asked Claude, "What's overdue across all clients?" Claude answered 15, matching the board's Overdue total.
3. **Mark a task done:** Claude marked #21, "Test license upload on Android" (Northwind Logistics), done; the live board showed it after a refresh.
4. **MCP Inspector:** The local Compose service over Streamable HTTP listed all six tools.

Extra: Asked Claude, "Move the homepage task to Friday." Claude moved #1 from 26 December 2026 to 1 January 2027.
