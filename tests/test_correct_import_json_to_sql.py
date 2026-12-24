import pytest
from fastapi.testclient import TestClient
from fastapi import Depends
from sqlalchemy.orm import Session, sessionmaker
from contextlib import contextmanager
from pathlib import Path
from contextlib import closing
import sqlite3


from app.api import app
from app.core.dependencies import get_db, get_planner, get_settings
from app.DBase.models import Base, TaskRow
from app.DBase.engine import make_engine
from app.DBase.session import create_session_factory
from app.main import build_service
from app.DBase.repositories import SqlTaskRepository
from app.main import sql_service_context
from app.cli import get_command
from app.main import run
from tests.test_session_for_http_and_cli import TrackingSession
from app.storage import JsonStorage
from app.services import PlannerService
from app.core.config import Settings


@pytest.fixture
def sql_database(tmp_path):
    database_file = tmp_path / "selection-practice.sqlite3"
    engine = make_engine(f"sqlite:///{database_file.as_posix()}")
    Base.metadata.create_all(engine)
    session_factory = create_session_factory(engine)

    previous_factory = getattr(app.state, "session_factory", None)
    had_factory = hasattr(app.state, "session_factory")
    app.state.session_factory = session_factory
    
    yield engine, session_factory

    if had_factory:
        app.state.session_factory = previous_factory
    else:
        del app.state.session_factory
    engine.dispose()


def get_sql_planner(db=Depends(get_db)):
    repository = SqlTaskRepository(db)
    return build_service(repository=repository, write_scope=db.begin)

@pytest.fixture
def test_http_json():
    storage = JsonStorage(Path(__file__).resolve().parents[1] / "data" / "rehearsal" / "routine.json")
    planner = build_service(storage)

    old_overrides = app.dependency_overrides.copy()

    test_settings = Settings(
        json_path=Path(__file__).resolve().parents[1] / "data" / "rehearsal" / "routine.json",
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

def test_correct_import_json_to_sql(test_http_json, monkeypatch, capsys):

    get_response = test_http_json.get(
            "/tasks/8",
        )

    assert get_response.status_code == 200
    assert get_response.json()["title"] == "Обычная отметка"

    answers = iter(["3", "8", "9"])
    
    def fake_input(a):
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)

    run(build_service(
        storage=JsonStorage(
            Path(__file__).resolve().parents[1] / "data" / "rehearsal" / "routine.json"
            )
        )
    )

    output = capsys.readouterr().out
    assert "[ ] 8. Обычная отметка" in output

    path = Path(__file__).resolve().parents[1] / "data" / "rehearsal" / "trial.sqlite3"
    uri = path.as_uri() + "?mode=ro"

    with closing(sqlite3.connect(uri, uri=True)) as db:
        tables = db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
        count_tables_defore_import = tables
        if ("tasks",) in tables:
            row = db.execute("SELECT COUNT(*) FROM tasks").fetchone()
            count_items_defore_import = row[0]
        else:
            count_items_defore_import = None

    assert count_tables_defore_import == []
    assert count_items_defore_import == None