# DECISIONS.md: Project #01, Project tracker in Claude

Status: S0–S16 and PR #21 (`feature/redesign-frontend`, shadcn/ui monochromatic redesign) are merged into `main`. S18 (`feature/s18-release`) performs final release verification, documentation updates, and gap checking.

## 1. What I built (2-3 lines)
A client project and task tracker with a Next.js (shadcn/ui, light/dark monochromatic) web app, a FastAPI + PostgreSQL backend, and a remote-ready Streamable HTTP / stdio MCP server. It supports two teams, a four-role hierarchy with QA approval, and per-user personal MCP keys (`ptm_...`). The MCP server exposes ten tools, two read-only resources, and two prompts through the same REST API.

## 2. Why this approach
- **Single backend service layer:** All date rules (`Asia/Kolkata`), visibility, QA redirects, approval checks, and name lookups live in `backend/app/services/`. Both the web app and Claude call the same endpoints so answers always match PostgreSQL.
- **MCP calls REST, never the DB:** `mcp-server/` holds no database credentials, runs the official `mcp` SDK 2.x (`MCPServer`), and enforces a 10s timeout with no automatic retries on writes.
- **Mentor-requested changes (S8–S16 + UI redesign):**
  - S8: roles, member management, safe reseeding, and transactional confirmed deletes.
  - S9: role-aware admin screens and member My Tasks UI.
  - S10: Table/Kanban views with drag-and-drop and status dropdown.
  - S11: `update_task_owner`, confirmed delete tools, `tracker://clients` / `tracker://team` resources, `weekly_client_summary` / `daily_standup` prompts.
  - S12: light-theme plain-CSS redesign.
  - S14: `teams` table (`Team Alpha`, `Team Beta`), 4-role hierarchy (`admin > ai_engineer > associate_ai_engineer > ai_intern`), `qa` status and approval rules.
  - S15: four-status Table/Kanban UI driven by `allowed_statuses`, QA redirect banner, Review queue, team filter, and role/team member controls.
  - S16: per-user hashed personal MCP keys (`mcp_keys`), JWT-only key management, removal of shared `MCP_API_KEY` / `X-API-Key`, remote-ready Streamable HTTP MCP server on `$PORT` with `/health`, `search_tasks` `owner="me"` / `pending_review`, and **Connect MCP** tab.
  - PR #21 (`feature/redesign-frontend`): switched frontend from plain CSS to **Tailwind CSS v4 + shadcn/ui** with monochromatic light/dark themes, collapsible sidebar, mobile `Sheet` drawer, `Recharts` grayscale Dashboard, `@dnd-kit/core` Kanban, and `Sonner` toasts. (Note: this replaced the earlier `AGENTS.md` "no Tailwind" constraint with explicit user approval.)
- **Considered and not picked:**
  - Importing backend service functions directly into MCP: couples containers and grants DB access to MCP.
  - Keeping a shared `MCP_API_KEY`: could not isolate users, enforce per-role QA rules, or revoke one user's access.
  - Caching user data or tokens in the MCP server: risked cross-user data leakage.

Screens:
1. **Login**: email and password, theme toggle.
2. **Dashboard**: live metrics, grayscale Recharts bar charts, project progress, upcoming/overdue table.
3. **Clients** (admin): searchable table, create/delete dialogs.
4. **Projects & Board** (admin): client/team/due filters, search, Table and `@dnd-kit` Kanban views, task detail/edit dialog, create project/task dialogs, projects list.
5. **My tasks** (non-admin): search, due filters, Table and Kanban views, QA redirect notice.
6. **Review queue** (admin, AI Engineer, Associate AI Engineer): Approve and Send back actions.
7. **Team & Admin** (admin): searchable member list, role/team/active controls, add member dialog.
8. **Connect MCP** (all roles): remote server URL copy, personal key lifecycle, custom connector steps, Windows `mcp-remote` config.

## 3. Data model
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
        text name "unique per client"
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
        text title "unique per project"
        text status "todo, in_progress, qa, done"
        date due_date "required"
        timestamptz created_at
        timestamptz updated_at
    }
```

- Overdue (`due_date < today` and `status != done`, including `qa`) and due this week (Monday–Sunday IST, not done) are calculated at read time in `Asia/Kolkata`.
- `mcp_keys` uses a partial unique index (`WHERE revoked_at IS NULL`) so each user has at most one active key while retaining revoked history.
- Seed data: 2 teams, 7 members (1 admin + 6 demo team members), 5 clients, 12 projects, 60 tasks. Demo clients/projects/tasks insert only when no clients exist; subsequent restarts never reset edits, deletions, or deactivated accounts.

## 4. Where AI is used and how
- Claude Desktop chooses among 10 MCP tools and can render 2 prompts; the backend makes **no** AI model calls.
- Plain code handles all filtering, counting, IST dates, role/team visibility, QA redirects, validation, and name lookups.
- Tool schemas are typed (`Literal` enums, ISO `date`, destructive hints). Unknown client/owner names return errors listing valid names.
- All delete tools default to `confirm=false` (preview with child counts, never deletes even if empty); descriptions require showing the preview and getting explicit user confirmation before `confirm=true`.
- Resources (`tracker://clients`, `tracker://team`) never include `password_hash`, and null out per-member counts when API lists are truncated.
- Prompts (`weekly_client_summary`, `daily_standup`) state totals from the backend, flag truncation, and never describe due-this-week done tasks as "completed this week" (completion dates are not stored).

## 5. How I handled messy input
- **Missing/blank/long fields:** rejected with clear field-level messages (max 200 chars; passwords min 8 chars).
- **Duplicates:** case-insensitive unique DB constraints return HTTP 409 even on concurrent requests.
- **Unknown client/owner/project:** clear 4xx message listing valid names (or 404 for unknown `project_id`).
- **Bad files:** not applicable (no file upload).
- **Timeouts:** 10s timeout on MCP REST calls, readable `ToolError`, no retries on writes.
- **Rate limits:** not implemented on the API.

## 6. Architecture and deployment
- **Docker Compose:** `db` (PostgreSQL 17), `backend` (FastAPI, migrations + seed on startup), `mcp` (Streamable HTTP on `127.0.0.1:8001/mcp`), `frontend` (Next.js on `3000`). Verified on a fresh clone (`ptfresh` project, no `.env`, empty volume): migrations `0001`–`0004` and seed `2 teams, 7 team_members, 5 clients, 12 projects, 60 tasks` succeeded.
- **Hosting:**
  - **Vercel:** frontend (`NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_MCP_URL`). Live URL: https://project-tracker-mcp.vercel.app.
  - **Railway:** backend + PostgreSQL + planned third service for `mcp-server` (not yet deployed in this repo).
- **Personal key security:**
  - Format `ptm_<random>`, generated with `secrets.token_urlsafe`.
  - Only SHA-256 hash (`key_hash`), short `key_prefix`, `created_at`, and `last_used_at` are stored. Plaintext key is returned once on generation.
  - `POST /auth/mcp-key` revokes the previous active key and inserts the new one in a single transaction.
  - Key management (`/auth/mcp-key`) and team-member management (`/team-members` writes) require a web login JWT and reject personal keys with `403`.
  - Deactivated users and revoked keys immediately return `401` on both REST and MCP.
  - Production startup refuses default/missing `JWT_SECRET`, `SEED_DEMO_PASSWORD`, and `SEED_ADMIN_PASSWORD`. Shared `MCP_API_KEY` and `X-API-Key` are removed.
- **Remote MCP server:**
  - Runs Starlette + `MCPServer.streamable_http_app(stateless_http=True)` on `$PORT` with open `GET /health`.
  - `BearerAuthMiddleware` validates every non-health HTTP request against `GET /auth/me` with zero caching or shared user state.
  - `TransportSecuritySettings` protects against DNS rebinding (allows local Docker hosts, `MCP_ALLOWED_HOSTS`, and `RAILWAY_PUBLIC_DOMAIN`).
  - Tools and prompts read `ctx.headers["authorization"]`. Static resources (`tracker://clients`, `tracker://team`) read a per-request `ContextVar` set and reset in `try/finally` inside `BearerAuthMiddleware` (because `mcp` 2.4.1 forbids `Context` injection on static resources). Verified concurrent isolation with automated tests.
  - Local stdio mode continues to work via `MCP_PERSONAL_KEY`.
- **S18 verification:**
  - Tracked files and Git history scanned for secrets/personal keys (only test fixture `ptm_test_stdio_key` in `mcp-server/test_server.py`).
  - Live local permission & isolation script passed against `localhost:8000` and `localhost:8001` (all temp keys revoked afterwards).

## 7. Cost and limits
**All figures below are rough estimates, not measured billing or current provider price quotes.**

- **Hosting estimates (monthly):**
  - Vercel frontend: Hobby tier **~$0/mo** (estimated free tier limits apply).
  - Railway PostgreSQL: **~$5/mo** (estimated usage-based starter footprint).
  - Railway Backend service (FastAPI): **~$5/mo** (estimated always-on small container).
  - **Railway MCP Server (third service, Streamable HTTP):** **~$3–5/mo** (estimated lightweight stateless container; shares Railway Hobby credit if on Hobby plan, otherwise billed incrementally by vCPU/RAM/egress).
  - Estimated total infra: **~$5–15/mo** depending on Railway plan credits and sleep/egress settings.
- **AI / Claude usage estimate:**
  - The app itself makes no paid AI API calls.
  - Illustrative planning estimate per Claude question: ~6,000 input + ~400 output tokens. At an assumed illustrative rate of $2/1M input and $10/1M output, that is **~$0.016 (~$0.02)** per query. On a Claude Desktop/Team subscription, usage counts against the user's plan instead of project billing.
- **Limits:**
  - REST `GET /tasks` defaults to 50 and caps at 200 (truncation flagged; no pagination).
  - MCP REST timeout is 10s with no retries.
  - No rate limiting, audit log, or automated frontend unit/E2E tests.

## 8. What I skipped and what I'd add next
- **Skipped (not required by backend/brief):** Settings screen, notification center, task priority field, MCP tool execution history, live auto-refresh/websockets, file uploads, embeddings/pgvector, task-completion timestamps, member-management MCP tools, rate limiting, audit logging, and task pagination.
- **What I'd add next:** Deploy the third Railway service for `mcp-server` and set `NEXT_PUBLIC_MCP_URL` in Vercel; run a full live Claude Desktop demo rehearsal covering all 10 tools, resources, prompts, QA approval, and personal key isolation; replace `images/board.png` with a screenshot of the new shadcn/ui UI; add automated Playwright E2E tests and API rate limiting.

## 9. Demo steps and what happened in each

The only previously recorded rehearsal was on **29 December 2026**, *before* S8–S18 (roles, teams, QA, personal MCP keys, and the shadcn/ui redesign):
1. **Board:** Shown on the live web app.
2. **Overdue:** Asked Claude "What's overdue across all clients?" — answered 15, matching the board's Overdue total.
3. **Mark a task done:** Claude marked #21 ("Test license upload on Android", Northwind Logistics) done; the board reflected it after refresh.
4. **MCP Inspector:** Listed the 6 tools present at that time.
- Extra: "Move the homepage task to Friday" moved #1 from 26 Dec 2026 to 1 Jan 2027.

**No post-S16 / post-S18 live Claude Desktop or MCP Inspector rehearsal has been recorded yet.** Do not treat the 29 December rehearsal as verification of the current 4-role QA workflow, personal MCP keys, 10 tools, 2 resources, 2 prompts, or shadcn/ui frontend.
