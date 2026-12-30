from functools import lru_cache
from urllib.parse import urlparse

from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_DB_HOSTS = {"localhost", "127.0.0.1", "db"}

DEFAULT_JWT_SECRET = "dev-jwt-secret-change-in-prod"
DEFAULT_MCP_API_KEY = "dev-mcp-api-key-change-in-prod"
DEFAULT_SEED_DEMO_PASSWORD = "demo-password-local"
DEFAULT_SEED_ADMIN_PASSWORD = "admin-password-local"


def normalize_database_url(url: str) -> str:
    """Convert postgresql:// or postgres:// URLs (such as Railway's) to psycopg3."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def is_local_database(url: str) -> bool:
    """Return True when the database URL points to a local host."""
    return urlparse(url).hostname in LOCAL_DB_HOSTS


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@db:5432/project_tracker"
    frontend_origin: str = "http://localhost:3000"
    port: int = 8000
    seed_demo_password: str = DEFAULT_SEED_DEMO_PASSWORD
    seed_admin_password: str = DEFAULT_SEED_ADMIN_PASSWORD
    jwt_secret: str = DEFAULT_JWT_SECRET
    jwt_expire_minutes: int = 480
    mcp_api_key: str = DEFAULT_MCP_API_KEY

    @property
    def sqlalchemy_database_url(self) -> str:
        return normalize_database_url(self.database_url)


def validate_production_secrets(settings: Settings) -> None:
    """Fail startup on non-local databases if secrets are missing or left as local defaults."""
    if is_local_database(settings.sqlalchemy_database_url):
        return

    invalid: list[str] = []
    if not settings.jwt_secret.strip() or settings.jwt_secret == DEFAULT_JWT_SECRET:
        invalid.append("JWT_SECRET")
    if not settings.mcp_api_key.strip() or settings.mcp_api_key == DEFAULT_MCP_API_KEY:
        invalid.append("MCP_API_KEY")
    if (
        not settings.seed_demo_password.strip()
        or settings.seed_demo_password == DEFAULT_SEED_DEMO_PASSWORD
    ):
        invalid.append("SEED_DEMO_PASSWORD")
    if (
        not settings.seed_admin_password.strip()
        or settings.seed_admin_password == DEFAULT_SEED_ADMIN_PASSWORD
        or settings.seed_admin_password == settings.seed_demo_password
    ):
        invalid.append("SEED_ADMIN_PASSWORD")

    if invalid:
        names = ", ".join(invalid)
        raise RuntimeError(
            f"Refusing to start against a non-local database without production values for: {names}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
