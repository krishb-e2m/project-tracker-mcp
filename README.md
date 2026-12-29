# Project Tracker in Claude

A client project and task tracker built for account managers, with a Next.js web app, a FastAPI REST API backed by PostgreSQL, and an MCP server (added in later slices) so Claude Desktop can query and update tasks through the same business rules.

## Status

- **Current slice:** S4 (`feature/create-forms`) — Protected create endpoints and forms for clients, projects, and tasks, with validation, duplicate handling, and data refresh after saves. The S3 task board and IST filters remain available.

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
- `NEXT_PUBLIC_API_URL`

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
