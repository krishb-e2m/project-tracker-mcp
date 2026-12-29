# Project #01: Project tracker in Claude

## Goal
Account managers track client projects in a web app and ask Claude things like "What's overdue for Brightside Studio?" or "Move the homepage task to Friday". Changes made through Claude must show in the web app after a refresh. Done means: create clients, projects and tasks (owner, status, due date); an MCP server with at least 4 clearly described tools with input schemas; answers match the database.
Demo: show board; ask "What's overdue across all clients?" and compare; mark a task done via Claude and refresh; show MCP Inspector listing the tools.

## Also read
docs/project-context.txt, docs/brief.md (local only, excluded from git) and DECISIONS.md. Follow the context file strictly. If you cannot open them, ask me to attach them.

## Rules
- Do exactly what is required, nothing more. Ask before changing the plan.
- Build ONE slice at a time, then stop and report.
- Branch from updated main, small commits, push, give the PR link (gh is not installed). I review and merge.
- Never say something works unless you ran it. List what is unverified.
- Never commit secrets. Keep .env.example, README.md, DECISIONS.md and the status below current.
- Keep code simple; I must be able to explain every line.
- My repo is my personal account (krishb-e2m/project-tracker-mcp), by choice. I am on Windows (use npm.cmd in PowerShell).

## Stack
frontend/: Next.js 16.5.3, TypeScript, App Router, src/, no Tailwind. backend/: FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 17, pytest, ruff; routes in app/api, logic in app/services, models in app/models. seed/ at repo root. mcp-server/: Python, official mcp SDK 2.x (from mcp.server import MCPServer, not FastMCP).

## Data and rules
clients, projects, team_members, tasks (owner nullable; status todo|in_progress|done; due_date required). Names and titles are unique case-insensitively (project per client, task per project).
Overdue: due before today and not done. Due this week: Monday to Sunday and not done. "Today" is Asia/Kolkata, calculated only in the service layer.

## Auth
POST /auth/login gives a JWT. Protected routes use the existing require_auth dependency: JWT, or X-API-Key equal to MCP_API_KEY. /health and login are open. Production refuses default secrets.

## Deployment and tests
Vercel: frontend (NEXT_PUBLIC_API_URL). Railway: backend and Postgres, root directory empty, RAILWAY_DOCKERFILE_PATH=backend/Dockerfile, FRONTEND_ORIGIN, JWT_SECRET, MCP_API_KEY, SEED_DEMO_PASSWORD. Merging to main deploys. Migrations and seed run on startup and must never reset changed data.
Checks: docker compose up -d --build; docker compose exec -T backend ruff check . ; docker compose exec -T backend pytest (separate _test database, never a remote one); frontend lint and build.

## Status
Done and live: S0 skeleton, S1 data model and seed, S2 auth, S3 board (GET /clients, /projects, /tasks in tracker_service.py).
Done on feature/create-forms: S4 create forms (POST /clients, /projects, /tasks with validation, duplicate handling, and refresh after creation).
Remaining:
S5 feature/mcp-read: mcp service; list_projects(client_name?), get_overdue_tasks(client_name?), search_tasks(query?, client_name?, owner_name?, status?, due?)
S6 feature/mcp-write: create_task(project_id, title, due_date, owner_name?), update_task_status(task_id, status), update_task_due_date(task_id, due_date), plus PATCH /tasks/{id}/status and /tasks/{id}/due-date
S7 feature/release: phone check, README (screenshot, schema diagram, live URL, login, env names, tests), gap check against Parts C and H

## MCP design (S5, S6)
Calls the REST API only (API_BASE_URL, MCP_API_KEY), never the database. 10s timeout, readable errors, no automatic retry on writes, small structured results. Descriptions say when to use each tool and what it returns; search asks the user when several tasks match. The compose service runs Streamable HTTP published on 127.0.0.1; Claude Desktop uses stdio from the same code via "docker compose exec -T mcp python server.py". Never print to stdout in stdio mode. MCP is not deployed.

## Report format
Branch, files changed, short explanation, what you ran and results, commits, PR link and short PR description, what is unverified, questions.
