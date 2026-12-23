from app.storage import JsonStorage
from app.main import build_service
import pytest
from app.api import app
from fastapi.testclient import TestClient
from app.core.dependencies import get_planner, get_settings
from app.core.config import Settings
from pathlib import Path

@pytest.fixture
def test_service(tmp_path):
    storage = JsonStorage(tmp_path / "tasks.json")
    planner = build_service(storage)

    old_overrides = app.dependency_overrides.copy()

    test_settings = Settings(
        json_path=Path("dummy.json"),
        app_name="Test",
        cookie_secure=False,
        database_url="sqlite:///:memory:"
    )

    app.dependency_overrides[get_planner] = lambda: planner
    app.dependency_overrides[get_settings] = lambda: test_settings

    try:
        with TestClient(app, follow_redirects=False) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(old_overrides)