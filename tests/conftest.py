"""
Pytest configuration – shared fixtures.

Uses SQLAlchemy's StaticPool so that all connections (including those
opened by the lifespan seed and the session factory) share the same
in-memory SQLite database.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, StaticPool
from sqlalchemy.orm import sessionmaker

import app.database as db_module
from app.database import Base, get_db
from app.main import app
from app.models import User

TEST_DATABASE_URL = "sqlite://"  # pure in-memory, shared via StaticPool


@pytest.fixture(scope="function")
def db():
    """
    Create a fresh shared-memory database for each test.

    StaticPool ensures every SQLAlchemy connection (lifespan seed, session
    factory, test session) touches the same in-memory SQLite instance.
    """
    test_engine = create_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    # Patch module-level engine & session factory BEFORE TestClient starts
    original_engine = db_module.engine
    original_session_local = db_module.SessionLocal
    db_module.engine = test_engine
    db_module.SessionLocal = TestingSessionLocal

    # Create schema
    Base.metadata.create_all(bind=test_engine)

    session = TestingSessionLocal()

    # Seed the default user that tests rely on
    session.add(User(id=1, name="Test User"))
    session.commit()

    yield session

    session.close()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()

    # Restore originals
    db_module.engine = original_engine
    db_module.SessionLocal = original_session_local


@pytest.fixture(scope="function")
def client(db):
    """FastAPI test client wired to the shared test DB session."""
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
