import pytest
from fastapi.testclient import TestClient
from fastapi import Depends
from sqlalchemy.orm import Session, sessionmaker
from contextlib import contextmanager
from pathlib import Path

from app.api import app
from app.core.dependencies import get_db, get_planner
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


def test_correct_import_json_to_sql(test_service, monkeypatch):

    answers = iter(["3", "8", "9"])
    
    def fake_input(a):
        return next(answers)

    # run(build_service(storage=JsonStorage(Path("C:\Users\User\Desktop\backend-course\studyhub\data\rehearsal\routine.json"))))
    
    monkeypatch.setattr("builtins.input", fake_input)
    run(build_service())
    
    # get_response = test_service.get(
    #         f"/tasks/8",
    #     )

    # print(get)