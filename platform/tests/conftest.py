"""
Shared test fixtures.

Points DATABASE_URL at a throwaway temp file *before* any app module is
imported, so the app's normal startup (which auto-seeds via the lifespan
handler in app.main) runs against a disposable database instead of the
real pricing_platform.db. Session-scoped and shared across tests -- keep
new tests order-independent (assert on specific rows/deltas, not global
counts) rather than assuming a pristine database.
"""

import base64
import os
import tempfile

import pytest

_fd, _DB_PATH = tempfile.mkstemp(suffix=".db")
os.close(_fd)
os.environ["DATABASE_URL"] = f"sqlite:///{_DB_PATH}"
os.environ.setdefault("ADMIN_USERNAME", "admin")
os.environ.setdefault("ADMIN_PASSWORD", "test-admin-password")


def pytest_sessionfinish(session, exitstatus):
    try:
        os.remove(_DB_PATH)
    except OSError:
        pass


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db():
    from app.database import SessionLocal

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def admin_auth_header():
    from app.config import ADMIN_PASSWORD, ADMIN_USERNAME

    token = base64.b64encode(f"{ADMIN_USERNAME}:{ADMIN_PASSWORD}".encode()).decode()
    # Origin matches TestClient's default base_url (http://testserver) --
    # real browser submissions from the /admin UI always carry this
    # header; the same-origin check in require_same_origin needs it.
    return {"Authorization": f"Basic {token}", "Origin": "http://testserver"}


@pytest.fixture()
def a_service(db):
    """The seeded contingency-recruitment-search service -- supports seniority, has exact benchmarks."""
    from app.models import Service

    return db.query(Service).filter_by(slug="contingency-recruitment-search").one()


@pytest.fixture()
def a_flat_service(db):
    """A seeded service with no seniority pricing and no exact benchmark rows (fallback-only)."""
    from app.models import Service

    return db.query(Service).filter_by(slug="talent-assessment-audit").one()
