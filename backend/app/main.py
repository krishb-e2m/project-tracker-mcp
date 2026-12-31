from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.clients import router as clients_router
from app.api.health import router as health_router
from app.api.projects import router as projects_router
from app.api.tasks import router as tasks_router
from app.api.team_members import router as team_members_router
from app.api.teams import router as teams_router
from app.config import get_settings, validate_production_secrets


@asynccontextmanager
async def lifespan(_: FastAPI):
    validate_production_secrets(get_settings())
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
    title="Project Tracker API",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

    origins = [origin.strip() for origin in settings.frontend_origin.split(",") if origin.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(teams_router)
    app.include_router(team_members_router)
    app.include_router(clients_router)
    app.include_router(projects_router)
    app.include_router(tasks_router)

    return app


app = create_app()
