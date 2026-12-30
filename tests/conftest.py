import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["SECRET_KEY"] = "test-only-signing-key-with-at-least-32-bytes"
os.environ["ALLOWED_ORIGINS"] = "http://localhost:3000"

from app.database import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture
def test_context(
    tmp_path: Path,
) -> Iterator[tuple[TestClient, sessionmaker]]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'isolated-test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        with test_session() as session:
            yield session

    application = create_app(initialize_schema=False)
    application.dependency_overrides[get_db] = override_get_db
    with TestClient(application) as client:
        yield client, test_session
    application.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
