# Project #01: Project tracker in Claude

## Goal
Account managers track client projects in a web app and ask Claude things like "What's overdue for Brightside Studio?" or "Move the homepage task to Friday". Changes made through Claude must show in the web app after a refresh. Done means: create clients, projects and tasks (owner, status, due date); an MCP server with at least 4 clearly described tools with input schemas; answers match the database.
Demo: show board; ask "What's overdue across all clients?" and compare; mark a task done via Claude and refresh; show MCP Inspector listing the tools.

## Also read
docs/project-context.txt, docs/brief.md (local only, excluded from git) and DECISIONS.md. Follow the context file strictly. If you cannot open them, ask me to attach them.

## Rules
- Do exactly what is required, nothing more. Ask before changing the plan.
- Build ONE slice at a time, then stop and report.
- Branch from updated main unless an approved slice explicitly builds on an unmerged slice; then branch from that slice's feature branch (S9 builds from `feature/roles`). Do not run `git add`, `git commit`, `git push`, or merge. After finishing, provide explicit PowerShell commands that stage only the changed file paths, make small logical commits, and push the branch. I review and merge.
- Never say something works unless you ran it. List what is unverified.
- Never commit secrets. Keep .env.example, README.md, DECISIONS.md and the status below current.
- Keep code simple; I must be able to explain every line.
- My repo is my personal account (krishb-e2m/project-tracker-mcp), by choice. I am on Windows (use npm.cmd in PowerShell).

## Stack
frontend/: Next.js 16.5.3, TypeScript, App Router, src/, Tailwind CSS v4, shadcn/ui (monochromatic light/dark), Recharts, @dnd-kit/core, next-themes, Sonner. backend/: FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 17, pytest, ruff; routes in app/api, logic in app/services, models in app/models. seed/ at repo root. mcp-server/: Python, official mcp SDK 2.x (from mcp.server import MCPServer, not FastMCP).

## Data and rules
teams (Team Alpha, Team Beta), clients, projects, team_members (role: admin|ai_engineer|associate_ai_engineer|ai_intern; team_id nullable for admin only, required otherwise), tasks (owner nullable; status todo|in_progress|qa|done; due_date required). Names and titles are unique case-insensitively (project per client, task per project, team name globally).
Role hierarchy: admin > ai_engineer > associate_ai_engineer > ai_intern.
Overdue: due before today and not done (including qa). Due this week: Monday to Sunday and not done. "Today" is Asia/Kolkata, calculated only in the service layer.

## Auth
POST /auth/login gives a JWT. Protected routes use the existing require_auth dependency: Bearer JWT or Bearer personal MCP key (`ptm_...`). Key management (`/auth/mcp-key`) and member management require a web login JWT. `/health` and login are open. Production refuses default secrets (`JWT_SECRET`, `SEED_DEMO_PASSWORD`, `SEED_ADMIN_PASSWORD`). The shared `MCP_API_KEY` is removed.

## Deployment and tests
Vercel: frontend (NEXT_PUBLIC_API_URL, NEXT_PUBLIC_MCP_URL). Railway: backend and Postgres (root directory empty, RAILWAY_DOCKERFILE_PATH=backend/Dockerfile, FRONTEND_ORIGIN, JWT_SECRET, SEED_DEMO_PASSWORD, SEED_ADMIN_PASSWORD) plus planned third service for mcp-server (mcp-server/Dockerfile, API_BASE_URL, MCP_ALLOWED_HOSTS). Merging to main deploys. Migrations and seed run on startup and must never reset changed data.
Checks: docker compose up -d --build; docker compose exec -T backend ruff check . ; docker compose exec -T backend pytest (separate _test database, never a remote one); frontend lint and build.

## Status
Done and live: S0 skeleton, S1 data model and seed, S2 auth, S3 board (GET /clients, /projects, /tasks in tracker_service.py).
Done and merged: S4 create forms (POST /clients, /projects, /tasks with validation, duplicate handling, and refresh after creation).
Done and merged: S5 read-only MCP server with list_projects, get_overdue_tasks, and search_tasks, all calling the protected REST API.
Done and merged: S6 adds create_task, update_task_status, and update_task_due_date MCP tools through the protected REST API, plus task status and due-date PATCH endpoints. The project owner tested S6 in Claude Desktop.
Done and merged: S7 phone-width review, release documentation, screenshot, and CI fix. The project owner rehearsed the demo on 29 December 2026; results are recorded in DECISIONS.md section 9.
All three GitHub Actions jobs passed on feature/release.
Done and merged: S8 (`feature/roles`) backend roles, membership management, safe reseeding, and transactional deletes.
Done and merged: S9 (`feature/role-ui`) role-based admin screens and member My Tasks UI.
Done and merged: S10 (`feature/kanban`) admin and member Kanban views with status updates.
Done and merged: S11 (`feature/mcp-extensions`) MCP owner updates, confirmed deletes, read-only resources, and summary prompts.
Done and merged: S12 (`feature/ui-redesign`) responsive visual and usability redesign of the existing frontend.
Done and merged: S13 (`feature/final-release`) final verification and release documentation.
Done and merged: S14 (`feature/roles-teams`) teams, 4-role hierarchy, and QA backend.
Done and merged: S15 (`feature/teams-ui`) QA and team UI.
Done and merged: S16 (`feature/personal-mcp`) — personal MCP keys, remote-ready Streamable HTTP MCP server, and Connect MCP tab.
Done and merged: PR #21 (`feature/redesign-frontend`) — Tailwind CSS v4 + shadcn/ui monochromatic light/dark redesign, Recharts Dashboard, and @dnd-kit/core Kanban.
Current slice: S18 (`feature/s18-release`) — final release verification, permissions check, fresh-clone check, documentation alignment, and CI checks.

## Mentor-requested roadmap
These are the approved next slices; build only the current slice and stop for review:

- S8 `feature/roles` (merged): backend roles, seed, and tests. Admin and MCP API key can do everything except only an admin JWT can add, activate, or deactivate team members. Members see their own tasks and can change only their status.
- S9 `feature/role-ui` (merged): admin Clients and Board controls, Team page, and member My Tasks UI.
- S10 `feature/kanban` (merged): Table/Kanban switch on admin Board and member My Tasks; status columns with counts; native drag and drop plus status dropdown.
- S11 `feature/mcp-extensions` (merged): retain the six existing MCP tools and add `update_task_owner`, `delete_task`, `delete_project`, and `delete_client`; add resources `tracker://clients` and `tracker://team`; add prompts `weekly_client_summary` and `daily_standup`. MCP reads and writes only through the REST API, never the database. Deletes preview with `confirm=false`; descriptions require showing the preview and waiting for a clear yes before `confirm=true`. Do not add member-management tools.
- S12 `feature/ui-redesign` (merged): visual and usability redesign of login, role-aware navigation, Clients, Board table/Kanban, My Tasks, Team, forms, confirmations, and state displays. Plain CSS; no API, database, MCP, or dependency changes.
- S13 `feature/final-release` (merged): release verification and documentation only. Check role permissions against the local API, verify a fresh clone with `docker compose up` and no `.env` using a separate Compose project/volume, audit README and DECISIONS.md against the brief and common context, and inspect tracked files and Git history for secrets. Do not modify or delete the existing local Compose volume.
- S14 `feature/roles-teams` (merged): teams, roles, QA status, visibility/approval rules, migration `0003_teams_roles_qa`, tests.
- S15 `feature/teams-ui` (merged): four status columns including QA in Table and Kanban driven by `allowed_statuses`, QA redirect notice, Review queue, team filter, and member role/team controls.
- S16 `feature/personal-mcp` (merged): per-user hashed personal MCP keys (`mcp_keys`), JWT-only key management endpoints, removal of shared `MCP_API_KEY` / `X-API-Key`, remote-ready Streamable HTTP MCP server on `$PORT` with `/health` and per-request Bearer auth, `search_tasks` `owner="me"` / `pending_review`, and Connect MCP tab for all roles.
- PR #21 `feature/redesign-frontend` (merged): monochromatic shadcn/ui + Tailwind CSS v4 + light/dark themes, Recharts Dashboard, @dnd-kit/core Kanban, mobile Sheet drawer.
- S18 `feature/s18-release` (current): final release audit, fresh-clone test, permissions check, README/DECISIONS alignment, Part C & Part H gap list, and CI verification.

## MCP design (S5, S6, S11)
Calls the REST API only (API_BASE_URL, MCP_API_KEY), never the database. 10s timeout, readable errors, no automatic retry on writes, small structured results. Descriptions say when to use each tool and what it returns; search asks the user when several tasks match. The compose service runs Streamable HTTP published on 127.0.0.1; Claude Desktop uses stdio from the same code via "docker compose exec -T mcp python server.py". Never print to stdout in stdio mode. MCP is not deployed.
S11 adds destructive-tool annotations and explicit preview/confirmation for every delete. `confirm=false` never deletes, even for empty records, and previews include child counts. The REST API's `calendar_week` filter supplies date-window tasks including done tasks without duplicating the service's date rules.

| Tool | Use when | API call | Returns |
|---|---|---|---|
| list_projects | finding a project or its id | GET /projects | id, name, client |
| get_overdue_tasks | any overdue question, one client or all | GET /tasks?due=overdue | today, total, counts per client, truncated, tasks |
| search_tasks | finding a task by words, owner, status, or due this week | GET /tasks with filters | total, truncated, tasks with ids |
| create_task | adding a task; get project_id from list_projects first | POST /tasks | created task |
| update_task_status | marking a task todo, in progress or done; search first for the id | PATCH /tasks/{id}/status | old and new status |
| update_task_due_date | moving a date; search first for the id | PATCH /tasks/{id}/due-date | old and new date |
| update_task_owner | assigning or unassigning a task; search first for the task id | PATCH /tasks/{id}/owner | old and new owner ids and names |
| delete_task | deleting a task after showing its preview and receiving a clear yes | DELETE /tasks/{id}?confirm=false/true | task identity and deletion state |
| delete_project | deleting a project after showing its preview and receiving a clear yes | DELETE /projects/{id}?confirm=false/true | project, client, task count, and deletion state |
| delete_client | deleting a client after showing its preview and receiving a clear yes | DELETE /clients/{id}?confirm=false/true | client, project/task counts, and deletion state |

The text above "Use when" and "Returns" must appear in each tool's description, because Claude chooses tools from it. Delete descriptions must tell Claude to show the `confirm=false` preview and wait for a clear yes before calling with `confirm=true`. No automatic retries, especially on writes.
Inputs are typed: enums for status and due, ISO dates for due_date.
Errors from the API (such as the list of valid client names) are passed back to Claude unchanged.
Resources: `tracker://clients` returns clients and projects; `tracker://team` returns members with active state and open/overdue counts, never password data. Counts use complete API results; a truncated result is flagged and its incomplete per-member counts are null.
Prompts: `weekly_client_summary(client_name)` includes overdue, due-this-week, and done tasks due this week. Completion dates are not stored, so do not call the last group "completed this week". `daily_standup` groups overdue and due-this-week tasks by owner, including unassigned. Both use backend totals and state when task lists are truncated.
SDK: use official `mcp` SDK 2.x with `MCPServer`; register tools/resources/prompts with its decorators, use typed schemas, and verify against the current official docs before coding.

## Report format
Branch, files changed, short explanation, what you ran and results, suggested small commits (with explicit PowerShell file paths), push command, PR link if one exists, short PR description, what is unverified, questions.
