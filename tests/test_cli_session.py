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

def test_filters_sql_repo(sql_database, monkeypatch):
    engine, session_factory = sql_database
    
    with sql_service_context(session_factory) as session:
        first_task = session.add_task(title="Отчёт 10% ноябрь", priority=2)
        second_task = session.add_task(title="Отчёт 10X", priority=4)
        third_task = session.add_task(title="Отчёт 101", priority=5)  
        
        history = []
        
        answers = iter([
                ("FiNd", 1),
                ("fiind", 1),
                ("find", 404),
                ("exit", None),
            ]
        )
        
        for item in answers:
            monkeypatch.setattr("builtins.input", lambda _: next(item))
            get_command()
        # session.[0]([1])
        
        # assert 
        
        # first_task = session.add_task(title="Отчёт 10% ноябрь", priority=2)
        # second_task = session.add_task(title="Отчёт 10X", priority=4)
        # third_task = session.add_task(title="Отчёт 101", priority=5)

        # session.patch_task(second_task.id, is_done=True)

        # all_tasks = session.list_tasks()
        # open_tasks = [task for task in all_tasks if task.is_done == False]
        # closed_tasks = [task for task in all_tasks if task.is_done == True]
        
        # select_all_tasks = session.select_tasks()

        # select_open_tasks = session.select_tasks(is_done=False)

        # select_closed_tasks = session.select_tasks(is_done=True)
        
        # assert select_all_tasks == all_tasks
        # assert select_closed_tasks == closed_tasks
        # assert select_open_tasks == open_tasks

        # all_tasks_ids_asc = sorted([task.id for task in session.list_tasks()], reverse=True)
        
        # select_all_tasks_ids_asc = [task.id for task in session.select_tasks(sort_desc=True)]

        # assert all_tasks_ids_asc == select_all_tasks_ids_asc

        # two_tasks = len(session.list_tasks()[:2])

        # select_two_tasks_limit = len(session.select_tasks(limit=2))

        # assert two_tasks == select_two_tasks_limit