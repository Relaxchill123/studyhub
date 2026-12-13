import pytest
from fastapi.testclient import TestClient
from fastapi import Depends
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.exc import IntegrityError
from contextlib import contextmanager

from app.api import app
from app.core.dependencies import get_db, get_planner
from app.DBase.models import Base, TaskRow
from app.DBase.engine import make_engine
from app.DBase.session import create_session_factory
from app.main import build_service
from app.DBase.repositories import SqlTaskRepository
from app.main import sql_service_context


@pytest.fixture
def sql_database(tmp_path):
    database_file = tmp_path / "done-delete-practice.sqlite3"
    engine = make_engine(database_url=f"sqlite:///{database_file.as_posix()}") # , echo=True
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

def test_delete_task_via_sql(sql_database, test_service):
    engine, session_factory = sql_database

    # with session_factory() as session:

    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_planner] = get_sql_planner

    client = TestClient(app)
    
    with sql_service_context(session_factory) as session:
        first_task = session.add_task(title="Проверить АРХИВ", priority=2)
        second_task = session.add_task(title="Сдать КЛЮЧИ", priority=4)

    with session_factory() as session:
        new_session_first_task = session.get(TaskRow, first_task.id)
        new_session_second_task = session.get(TaskRow, second_task.id)

        new_session_first_task.tags = ["бумаги"]
        new_session_second_task.tags = ["срок", "офис"]

        session.commit()

    with sql_service_context(session_factory) as session:
        session.patch_task(task_id=first_task.id, is_done=True)
        

    with sql_service_context(session_factory) as session:
        second_task_after_mark_done = session.mark_done_tasks(
            second_task.id
        )

    with session_factory() as session:
        second_task_after = session.get(TaskRow, second_task.id)
        assert second_task_after.is_done == True
        assert session.get(TaskRow, 3) == None