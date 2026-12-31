# DECISIONS.md: Project #01, Project tracker in Claude

Status: S0-S15 are merged into `main`. S16 (`feature/personal-mcp`) replaces the shared `MCP_API_KEY` with per-user personal MCP keys, adds a remote-ready Streamable HTTP MCP server with `/health` and per-request Bearer auth, and adds the **Connect MCP** tab for all roles.

## 1. What I built (2-3 lines)
The web app tracks client projects and tasks, with separate admin and member access. A local MCP server exposes ten tools, two read-only resources, and two prompts through the same REST API.
The backend applies access control, validation, task/date rules, and confirmed deletes; it makes no AI model calls.

Mentor-requested changes: S8 added roles, member management, and confirmed deletion endpoints; S10 added Kanban; S11 added MCP resources, prompts, owner assignment, and confirmed deletes; S12 redesigned the UI. S9 added the role-aware admin and member screens.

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
        text name "unique per client"
        timestamptz created_at
    }
    tasks {
        int id PK
        int project_id FK
        int owner_id FK "nullable = unassigned"
        text title "unique per project"
        text status "todo, in_progress, qa, done"
        date due_date "required"
        timestamptz created_at
        timestamptz updated_at
    }
    team_members {
        int id PK
        int team_id FK "nullable for admin only"
        text name
        text email "unique"
        text password_hash
        text role "admin | ai_engineer | associate_ai_engineer | ai_intern"
        boolean is_active
    }
```

- A task reaches its client through its project, so the client is stored only once.
- Overdue and due this week are calculated, not stored, so they cannot go stale.
- Overdue: due date before today and status not done.
- Due this week: due date in the current Monday to Sunday week and status not done.
- "Today" is calculated in one place, in the `Asia/Kolkata` timezone.

Seed data: 2 teams (`Team Alpha`, `Team Beta`), 6 demo team members (one `ai_engineer`, one `associate_ai_engineer`, and one `ai_intern` per team), 1 admin (`team_id = null`), 5 clients, 12 projects, 60 tasks. Due dates are relative to the day the seed runs, so some tasks are always overdue. Demo clients, projects, and tasks are inserted only when the database has no clients; subsequent runs preserve edits, deletions, changed roles/teams, and inactive members.

## 4. Where AI is used and how
- Claude Desktop chooses among ten MCP tools and can render two MCP prompts. The MCP server calls the REST API; backend code applies filters, calculates counts and IST dates, and updates tasks. The backend makes no AI model calls.
- **Tools:** the original six (`list_projects`, `get_overdue_tasks`, `search_tasks`, `create_task`, `update_task_status`, and `update_task_due_date`) plus `update_task_owner`, `delete_task`, `delete_project`, and `delete_client`.
- Owner assignment resolves an active team-member name to the ID expected by the API. `null` unassigns. The response includes old and new IDs and names.
- All deletes default to `confirm=false`, which returns a preview and never deletes, including for empty records. Descriptions tell Claude to show the preview and wait for a clear yes before calling with `confirm=true`; the SDK marks these tools destructive. Writes are not retried.
- **Resources:** `tracker://clients` returns clients with projects; `tracker://team` returns members with active state and open/overdue counts, never password hashes. Counts are calculated only from complete task lists; truncated result sets mark the affected counts unavailable.
- **Prompts:** `weekly_client_summary(client_name)` includes overdue, due-this-week, and done tasks due this week. It does not claim that done tasks were completed this week because completion dates are not stored. `daily_standup` groups overdue and due-this-week tasks by owner, including unassigned. Prompts use API totals and identify truncated lists.
- **Plain code** does all filtering, counting, date rules, permission checks, name lookup, and input validation.
- **Checks:** the SDK generates typed input schemas and destructive hints. Unknown names return an error listing valid names. Tools and prompts return small structured results; task totals come from the backend, and truncated lists are identified. Destructive calls require the caller to inspect a preview and explicitly confirm.

## 5. How I handled messy input

- **Missing fields:** create requests reject blank or over-200-character text with a message naming the field. New team-member passwords must be at least 8 characters. Owner is optional.
- **Duplicates:** case-insensitive database constraints protect client names, project names per client, and task titles per project; conflicts return HTTP 409, including concurrent creates. Member email is also unique.
- **Unknown client or owner:** clear error with valid names; nothing is created.
- **Bad files:** not applicable, as the project has no file upload.
- **Timeouts:** MCP REST calls wait 10 seconds, then return a readable error. Requests are not retried, including writes.
- **Rate limits:** the API does not currently enforce per-user or per-key rate limits.

## 6. Architecture and deployment

- Docker Compose services: `frontend`, `backend`, `db`, and `mcp`. `backend` builds from the repo root using `backend/Dockerfile` so it includes both `backend/migrations/` and root `seed/`, and runs `alembic upgrade head && python -m seed.load_seed` on startup.
- Vercel: frontend. Railway: backend and PostgreSQL.
- Live frontend: https://project-tracker-mcp.vercel.app. The sign-in form loaded in the browser during S13. Production login was not attempted because credentials are shared privately; protected data and Railway API/database health were not verified.
- The local MCP server can point at the local or the Railway backend through `API_BASE_URL`.
- S5 read tools: `list_projects`, `get_overdue_tasks`, and `search_tasks`. S6 write tools: `create_task`, `update_task_status`, and `update_task_due_date`; they call `POST /tasks` and the two protected task PATCH endpoints. MCP remains local and is not deployed.
- Auth: email and password give a token (JWT) for the web app; the MCP server sends an API key. `/health` and login are open. S8 checks a user's current role and active status from PostgreSQL for each JWT-authenticated request. The seeded admin uses `admin@e2m.example` and `SEED_ADMIN_PASSWORD`; production refuses a missing/default value or a password matching `SEED_DEMO_PASSWORD`.
- S8 permissions: admins and the API key have the existing client/project/task permissions; members list only their tasks and can change only their own task status. Only an admin JWT can create, activate, or deactivate accounts; the API key may still list team members. Inactive members cannot log in, their old tokens stop working, and they cannot be newly assigned tasks.
- S8 deletion endpoints require `confirm=true` to delete a project or client with children. A missing confirmation returns HTTP 409 with child counts and leaves the database unchanged. Confirmed deletes use one database transaction.
- Added to the common repo structure: `mcp-server/` with its own Dockerfile.
- The MCP HTTP endpoint is bound to localhost. Claude Desktop launches the same server code over stdio; the Inspector connects over Streamable HTTP.
- S11's REST API support keeps date-window rules in the service: `GET /tasks?due=calendar_week` includes done tasks as well as open tasks for the weekly summary. `DELETE /tasks/{id}`, `/projects/{id}`, and `/clients/{id}` with `confirm=false` return previews without deleting; confirmed requests delete in one transaction. The web app explicitly confirms its task delete after the S11 API default changed to require confirmation.
- S13 checked permissions against the local running API as admin JWT, member JWT, MCP API key, anonymous caller, and a member with an already-issued token after deactivation. Temporary task/project/client records were removed and the seeded member was restored.
- S13 also started a clean local clone with no `.env` and an initially absent, uniquely named PostgreSQL volume. All four Compose services started; seeded admin and member logins worked and the seed returned 5 clients, 12 projects, and 60 tasks. The existing local Compose volume was not removed.

## 7. Cost and limits
Estimate, not measured or a current provider price quote.

- The app itself makes no paid AI calls.
- A planning example for one Claude question is 6,000 input and 400 output tokens. At an illustrative assumed rate of $2 per million input tokens and $10 per million output tokens, that is about $0.016 (roughly $0.02). The token counts and rates are estimates, not measured usage or a verified current price; the actual cost depends on the selected model, context, number of tool calls, and plan. A Claude app plan may count usage against its plan rather than bill this project.
- The REST task-list limit defaults to 50 and accepts at most 200; long lists are marked truncated, with no page/offset navigation. MCP calls time out after 10 seconds and are not automatically retried. The API has no rate limiting or audit log.

## 8. What I skipped and what I'd add next
Skipped: a publicly deployed/remote MCP service, live auto-refresh, embeddings/pgvector, file uploads, and a task-completion timestamp. Team-member changes remain admin-JWT-only and are not MCP tools. Rate limiting, audit logging, and task-list pagination are not implemented.

Mentor-requested roadmap: S8 roles, member management, and backend deletes; S9 admin/My Tasks UI; S10 Kanban; S11 MCP owner/delete tools, resources, and prompts; and S12 visual redesign are merged. S13 performs final verification and documentation only. S11 does not include adding or deactivating team members.

What I'd add next: none beyond the approved roadmap.

## 9. Demo steps and what happened in each

The previously recorded rehearsal was on 29 December 2026, before the S8-S12 mentor-requested changes. These are the results recorded for that rehearsal; they do not verify the current role UI, all ten tools, resources, prompts, or delete confirmations:

1. **Board:** Shown on the live web app.
2. **Overdue:** Asked Claude, "What's overdue across all clients?" Claude answered 15, matching the board's Overdue total.
3. **Mark a task done:** Claude marked #21, "Test license upload on Android" (Northwind Logistics), done; the live board showed it after a refresh.
4. **MCP Inspector:** The local Compose service over Streamable HTTP listed all six tools.

Extra: Asked Claude, "Move the homepage task to Friday." Claude moved #1 from 26 December 2026 to 1 January 2027.

No full Claude Desktop/Inspector rehearsal of the post-S11 tools, resources, prompts, and role-aware UI was recorded for S13. The local HTTP checks above are API/Compose verification, not a replacement for that demo.
