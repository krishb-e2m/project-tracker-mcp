# Project Tracker in Claude

A client project and task tracker built for account managers, with a Next.js web app, a FastAPI REST API backed by PostgreSQL, and an MCP server (added in later slices) so Claude Desktop can query and update tasks through the same business rules.

## Status

- **Current slice:** S0 (`feature/skeleton`) — FastAPI `/health` endpoint, Next.js frontend calling `/health`, Docker Compose (`db`, `backend`, `frontend`), and GitHub Actions CI.

## Screenshot

_Pending first deployment._

## Live URL & Demo Login

- **Live URL:** _Pending deployment (Vercel + Railway)._
- **Demo login:** _Added in S1/S2._

## Run with Docker

From the repository root (works on a fresh clone with safe local defaults):

```bash
docker compose up --build
```

Then open:
- Frontend: http://localhost:3000
- Backend `/health`: http://localhost:8000/health

## Environment Variables

Names only (see `.env.example` for local defaults):

- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `POSTGRES_DB`
- `DATABASE_URL`
- `PORT`
- `FRONTEND_ORIGIN`
- `NEXT_PUBLIC_API_URL`

## Database Schema

_Planned (tables and migrations will be added in S1):_

```mermaid
erDiagram
    clients ||--o{ projects : has
    projects ||--o{ tasks : has
    team_members |o--o{ tasks : owns
```

## Run Tests & Lint

### Backend

```bash
cd backend
ruff check .
pytest
```

### Frontend

```bash
cd frontend
npm run lint
npm run build
```
