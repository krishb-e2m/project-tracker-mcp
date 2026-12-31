from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.deps import get_db
from app.config import Settings, get_settings, validate_production_secrets
from app.main import app
from app.models import McpKey, Task, TeamMember
from app.services.auth_service import hash_mcp_key, issue_personal_mcp_key
from seed.load_seed import hash_password, seed_data


@pytest.fixture()
def api_client(db_session):
    """FastAPI TestClient wired to the isolated *_test database session."""
    seed_data(db_session)

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_login_success(api_client: TestClient) -> None:
    password = get_settings().seed_demo_password
    response = api_client.post(
        "/auth/login",
        json={"email": "AARAV@E2M.EXAMPLE", "password": password},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str) and len(body["access_token"]) > 10
    assert body["member"]["email"] == "aarav@e2m.example"
    assert "password_hash" not in body["member"]


def test_admin_login_and_auth_me(api_client: TestClient) -> None:
    settings = get_settings()
    login = api_client.post(
        "/auth/login",
        json={"email": "admin@e2m.example", "password": settings.seed_admin_password},
    )
    assert login.status_code == 200
    response = api_client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
    )
    assert response.status_code == 200
    assert response.json() == {
        "id": login.json()["member"]["id"],
        "name": "Project Admin",
        "email": "admin@e2m.example",
        "role": "admin",
        "team_id": None,
        "team": None,
    }


def test_shared_api_key_header_is_rejected(api_client: TestClient) -> None:
    resp = api_client.get(
        "/team-members",
        headers={"X-API-Key": "dev-mcp-api-key-change-in-prod"},
    )
    assert resp.status_code == 401


def test_personal_mcp_key_lifecycle_and_auth_rules(api_client: TestClient, db_session) -> None:
    settings = get_settings()
    admin_login = api_client.post(
        "/auth/login",
        json={"email": "admin@e2m.example", "password": settings.seed_admin_password},
    )
    admin_jwt = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}
    aarav_login = api_client.post(
        "/auth/login",
        json={"email": "aarav@e2m.example", "password": settings.seed_demo_password},
    )
    aarav_jwt = {"Authorization": f"Bearer {aarav_login.json()['access_token']}"}

    # Initial status has no key
    status_before = api_client.get("/auth/mcp-key", headers=aarav_jwt)
    assert status_before.status_code == 200
    assert status_before.json() == {
        "has_key": False,
        "key_prefix": None,
        "created_at": None,
        "last_used_at": None,
    }

    # Generate key (plaintext shown once, only hash stored)
    issued = api_client.post("/auth/mcp-key", headers=aarav_jwt)
    assert issued.status_code == 200
    raw_key_1 = issued.json()["key"]
    assert raw_key_1.startswith("ptm_")
    assert issued.json()["key_prefix"] == raw_key_1[:12]

    stored = db_session.scalar(
        select(McpKey).where(McpKey.key_hash == hash_mcp_key(raw_key_1))
    )
    assert stored is not None
    assert stored.key_hash != raw_key_1
    assert stored.revoked_at is None

    # GET /auth/mcp-key never returns plaintext key
    status_after = api_client.get("/auth/mcp-key", headers=aarav_jwt)
    assert status_after.status_code == 200
    assert status_after.json()["has_key"] is True
    assert "key" not in status_after.json()
    assert raw_key_1 not in status_after.text

    # Personal key works on GET /auth/me and updates last_used_at
    key_1_headers = {"Authorization": f"Bearer {raw_key_1}"}
    me_resp = api_client.get("/auth/me", headers=key_1_headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "aarav@e2m.example"
    assert me_resp.json()["role"] == "ai_engineer"

    status_used = api_client.get("/auth/mcp-key", headers=aarav_jwt)
    assert status_used.json()["last_used_at"] is not None

    # Personal key cannot manage keys (even its own)
    assert api_client.get("/auth/mcp-key", headers=key_1_headers).status_code == 403
    assert api_client.post("/auth/mcp-key", headers=key_1_headers).status_code == 403
    assert api_client.delete("/auth/mcp-key", headers=key_1_headers).status_code == 403

    # Admin personal key works on /auth/me & /clients, but CANNOT manage members or keys
    admin_raw_key, _ = issue_personal_mcp_key(db_session, admin_login.json()["member"]["id"])
    admin_key_headers = {"Authorization": f"Bearer {admin_raw_key}"}
    assert api_client.get("/auth/me", headers=admin_key_headers).status_code == 200
    assert api_client.get("/clients", headers=admin_key_headers).status_code == 200
    assert api_client.get("/auth/mcp-key", headers=admin_key_headers).status_code == 403
    assert (
        api_client.post(
            "/team-members",
            json={
                "name": "Blocked",
                "email": "blocked.by.key@e2m.example",
                "password": "password-123",
                "role": "ai_intern",
                "team_id": 1,
            },
            headers=admin_key_headers,
        ).status_code
        == 403
    )

    # Regenerating revokes old key in the same transaction
    regen = api_client.post("/auth/mcp-key", headers=aarav_jwt)
    assert regen.status_code == 200
    raw_key_2 = regen.json()["key"]
    assert raw_key_2 != raw_key_1
    assert api_client.get("/auth/me", headers=key_1_headers).status_code == 401
    key_2_headers = {"Authorization": f"Bearer {raw_key_2}"}
    assert api_client.get("/auth/me", headers=key_2_headers).status_code == 200

    # Revoking invalidates the active key immediately
    revoke = api_client.delete("/auth/mcp-key", headers=aarav_jwt)
    assert revoke.status_code == 200
    assert revoke.json() == {"revoked": True}
    assert api_client.get("/auth/me", headers=key_2_headers).status_code == 401

    # Inactive user's personal key fails
    rohan = db_session.scalar(
        select(TeamMember).where(func.lower(TeamMember.email) == "rohan@e2m.example")
    )
    assert rohan is not None
    rohan_key, _ = issue_personal_mcp_key(db_session, rohan.id)
    rohan_headers = {"Authorization": f"Bearer {rohan_key}"}
    assert api_client.get("/auth/me", headers=rohan_headers).status_code == 200
    assert (
        api_client.patch(
            f"/team-members/{rohan.id}",
            json={"is_active": False},
            headers=admin_jwt,
        ).status_code
        == 200
    )
    assert api_client.get("/auth/me", headers=rohan_headers).status_code == 401


def test_two_users_personal_keys_are_isolated(api_client: TestClient, db_session) -> None:
    alpha_intern = db_session.scalar(
        select(TeamMember).where(func.lower(TeamMember.email) == "rohan@e2m.example")
    )
    beta_intern = db_session.scalar(
        select(TeamMember).where(func.lower(TeamMember.email) == "meera@e2m.example")
    )
    assert alpha_intern is not None and beta_intern is not None

    rohan_key, _ = issue_personal_mcp_key(db_session, alpha_intern.id)
    meera_key, _ = issue_personal_mcp_key(db_session, beta_intern.id)

    rohan_tasks = api_client.get(
        "/tasks?limit=200", headers={"Authorization": f"Bearer {rohan_key}"}
    ).json()
    meera_tasks = api_client.get(
        "/tasks?limit=200", headers={"Authorization": f"Bearer {meera_key}"}
    ).json()
    assert all(t["owner"] == "Rohan Kapoor" for t in rohan_tasks["items"])
    assert all(t["owner"] == "Meera Patel" for t in meera_tasks["items"])
    assert rohan_tasks["items"] and all(
        t["owner"] != "Meera Patel" for t in rohan_tasks["items"]
    )


def test_login_unknown_email_and_wrong_password_same_error(api_client: TestClient) -> None:
    unknown_resp = api_client.post(
        "/auth/login",
        json={"email": "nobody@e2m.example", "password": "wrong"},
    )
    wrong_pw_resp = api_client.post(
        "/auth/login",
        json={"email": "aarav@e2m.example", "password": "wrong-password"},
    )

    assert unknown_resp.status_code == 401
    assert wrong_pw_resp.status_code == 401
    assert unknown_resp.json() == wrong_pw_resp.json()
    assert unknown_resp.json() == {"detail": "Invalid email or password"}


def test_team_members_requires_auth(api_client: TestClient) -> None:
    response = api_client.get("/team-members")
    assert response.status_code == 401


def test_team_members_with_valid_jwt(api_client: TestClient) -> None:
    settings = get_settings()
    login_resp = api_client.post(
        "/auth/login",
        json={"email": "admin@e2m.example", "password": settings.seed_admin_password},
    )
    token = login_resp.json()["access_token"]

    response = api_client.get(
        "/team-members",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    members = response.json()
    assert len(members) == 7
    assert set(members[0].keys()) == {"id", "name", "email", "role", "team_id", "team", "is_active"}
    assert all("password_hash" not in member for member in members)


def test_team_members_with_expired_jwt(api_client: TestClient) -> None:
    settings = get_settings()
    expired_token = jwt.encode(
        {
            "sub": "1",
            "email": "aarav@e2m.example",
            "exp": datetime.now(UTC) - timedelta(minutes=5),
        },
        settings.jwt_secret,
        algorithm="HS256",
    )
    response = api_client.get(
        "/team-members",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401


def test_team_members_with_invalid_jwt(api_client: TestClient) -> None:
    response = api_client.get(
        "/team-members",
        headers={"Authorization": "Bearer not-a-valid-jwt"},
    )
    assert response.status_code == 401


def test_team_members_with_admin_personal_key(api_client: TestClient, db_session) -> None:
    admin = db_session.scalar(
        select(TeamMember).where(func.lower(TeamMember.email) == "admin@e2m.example")
    )
    assert admin is not None
    raw_key, _ = issue_personal_mcp_key(db_session, admin.id)

    ok_resp = api_client.get(
        "/team-members",
        headers={"Authorization": f"Bearer {raw_key}"},
    )
    assert ok_resp.status_code == 200
    assert len(ok_resp.json()) == 7

    bad_resp = api_client.get(
        "/team-members",
        headers={"Authorization": "Bearer ptm_invalid_key"},
    )
    assert bad_resp.status_code == 401


def test_reseed_updates_password_only_when_changed(db_session) -> None:
    seed_data(db_session, demo_password="old-demo-password")

    custom_hash = hash_password("custom-member-secret")
    team_id = db_session.scalar(
        select(TeamMember.team_id).where(func.lower(TeamMember.email) == "aarav@e2m.example")
    )
    assert team_id is not None
    custom_member = TeamMember(
        name="Custom Member",
        email="custom@e2m.example",
        password_hash=custom_hash,
        role="ai_intern",
        team_id=team_id,
    )
    db_session.add(custom_member)
    db_session.flush()

    task_count_before = db_session.scalar(select(func.count(Task.id)))

    # Re-seed with new demo password
    seed_data(db_session, demo_password="new-demo-password")

    aarav = db_session.scalar(
        select(TeamMember).where(func.lower(TeamMember.email) == "aarav@e2m.example")
    )
    assert aarav is not None
    assert bcrypt.checkpw(b"new-demo-password", aarav.password_hash.encode("utf-8"))
    assert not bcrypt.checkpw(b"old-demo-password", aarav.password_hash.encode("utf-8"))

    # Non-seeded member and tasks must remain untouched
    refreshed_custom = db_session.scalar(
        select(TeamMember).where(func.lower(TeamMember.email) == "custom@e2m.example")
    )
    assert refreshed_custom is not None
    assert refreshed_custom.password_hash == custom_hash
    assert db_session.scalar(select(func.count(Task.id))) == task_count_before

    # Clean up custom member and restore default demo password for repeated test runs
    db_session.delete(refreshed_custom)
    db_session.commit()
    seed_data(db_session, demo_password=get_settings().seed_demo_password)


def test_validate_production_secrets() -> None:
    # Local database allows local defaults
    validate_production_secrets(
        Settings(database_url="postgresql+psycopg://postgres:postgres@db:5432/project_tracker")
    )

    # Non-local database with defaults must fail with clear variable names (no MCP_API_KEY)
    with pytest.raises(RuntimeError) as exc_info:
        validate_production_secrets(
            Settings(database_url="postgresql://user:pass@postgres.railway.internal:5432/railway")
        )
    msg = str(exc_info.value)
    assert "JWT_SECRET" in msg
    assert "SEED_DEMO_PASSWORD" in msg
    assert "SEED_ADMIN_PASSWORD" in msg
    assert "MCP_API_KEY" not in msg

    # Non-local database with custom secrets passes without MCP_API_KEY
    validate_production_secrets(
        Settings(
            database_url="postgresql://user:pass@postgres.railway.internal:5432/railway",
            jwt_secret="prod-jwt-secret-value",
            seed_demo_password="prod-demo-password-value",
            seed_admin_password="prod-admin-password-value",
        )
    )


def test_production_requires_distinct_admin_seed_password() -> None:
    production_url = "postgresql://user:pass@postgres.railway.internal:5432/railway"
    with pytest.raises(RuntimeError, match="SEED_ADMIN_PASSWORD"):
        validate_production_secrets(
            Settings(
                database_url=production_url,
                jwt_secret="prod-jwt-secret-value",
                seed_demo_password="prod-demo-password-value",
                seed_admin_password="prod-demo-password-value",
            )
        )
