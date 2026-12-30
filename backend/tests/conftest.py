from urllib.parse import urlparse, urlunparse

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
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
    """Recreate the local *_test database, migrate it, and return an engine."""
    test_url = get_safe_test_database_url()
    parsed = urlparse(test_url)
    test_db_name = parsed.path.lstrip("/")
    admin_url = urlunparse(parsed._replace(path="/postgres"))

    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as conn:
            quoted_test_db_name = admin_engine.dialect.identifier_preparer.quote_identifier(
                test_db_name
            )
            conn.exec_driver_sql(f"DROP DATABASE IF EXISTS {quoted_test_db_name} WITH (FORCE)")
            conn.exec_driver_sql(f"CREATE DATABASE {quoted_test_db_name}")
    finally:
        admin_engine.dispose()

    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", test_url)
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(test_url, pool_pre_ping=True)
    try:
        yield engine
    finally:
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
    try:
        with testing_session_local() as session:
            yield session
    finally:
        try:
            if transaction.is_active:
                transaction.rollback()
        finally:
            connection.close()
