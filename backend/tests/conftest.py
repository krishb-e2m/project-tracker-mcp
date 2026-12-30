from urllib.parse import urlparse, urlunparse

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import get_settings

LOCAL_TEST_HOSTS = {"localhost", "127.0.0.1", "db"}


def get_safe_test_database_url() -> str:
    """Return a local *_test PostgreSQL URL and refuse non-local or non-test targets."""
    base_url = get_settings().sqlalchemy_database_url
    parsed = urlparse(base_url)

    if parsed.hostname not in LOCAL_TEST_HOSTS:
        raise RuntimeError(
            f"Refusing to run tests against non-local database host: {parsed.hostname!r}"
        )

    db_name = parsed.path.lstrip("/")
    test_db_name = db_name if db_name.endswith("_test") else f"{db_name}_test"
    return urlunparse(parsed._replace(path=f"/{test_db_name}"))


@pytest.fixture(scope="session")
def test_engine():
    """Create the local test database if needed, run Alembic migrations, and return engine."""
    test_url = get_safe_test_database_url()
    parsed = urlparse(test_url)
    test_db_name = parsed.path.lstrip("/")
    admin_url = urlunparse(parsed._replace(path="/postgres"))

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": test_db_name},
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{test_db_name}"'))
    admin_engine.dispose()

    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", test_url)
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(test_url, pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(test_engine):
    """Provide a transaction-isolated session bound to the local *_test database."""
    connection = test_engine.connect()
    transaction = connection.begin()
    testing_session_local = sessionmaker(
        bind=connection,
        autoflush=False,
        autocommit=False,
        join_transaction_mode="create_savepoint",
    )
    with testing_session_local() as session:
        yield session
    transaction.rollback()
    connection.close()
