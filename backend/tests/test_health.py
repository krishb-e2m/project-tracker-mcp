from fastapi.testclient import TestClient

from app.config import normalize_database_url
from app.main import app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "project-tracker-api"}


def test_root_returns_hello_message() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Project Tracker API"}


def test_normalize_database_url_converts_railway_scheme() -> None:
    assert (
        normalize_database_url("postgresql://user:pass@host:5432/db")
        == "postgresql+psycopg://user:pass@host:5432/db"
    )
    assert (
        normalize_database_url("postgres://user:pass@host:5432/db")
        == "postgresql+psycopg://user:pass@host:5432/db"
    )
    assert (
        normalize_database_url("postgresql+psycopg://user:pass@host:5432/db")
        == "postgresql+psycopg://user:pass@host:5432/db"
    )
