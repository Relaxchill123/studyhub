import pytest
from fastapi.testclient import TestClient
from fastapi import Depends
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy import case, select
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


@pytest.fixture
def sql_database(tmp_path):
    database_file = tmp_path / "stats.sqlite3"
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

def test_filters_sql_repo(sql_database):
    engine, session_factory = sql_database

    with session_factory() as session:
        first_task = TaskRow(id=1, title='Выполнить 72.3', is_done=False, priority=2, tags=[], title_normalized='выполнить 72.3')
        second_task = TaskRow(id=2, title='Выполнить 72.3', is_done=True, priority=2, tags=[], title_normalized='выполнить 72.3')
        third_task = TaskRow(id=3, title='Выполнить практику 74', is_done=False, priority=2, tags=[], title_normalized='выполнить практику 74')
        
        session.add(first_task)
        session.add(second_task)
        session.add(third_task)

        session.commit()

    with sql_service_context(session_factory) as session:
        session.select_tasks(is_done=False)
        
        ticket = case((TaskRow.is_done == True, TaskRow.id), else_=None)
        statement = select(TaskRow.id, ticket).order_by(TaskRow.id)
        
        open_tasks = session.select_tasks(is_done=False)
        closed_tasks = session.select_tasks(is_done=True)

        engine.echo = True

        stats_repo = session.get_stats()

        with session_factory() as session:
            cases = session.execute(statement).all()

            stats = {
                'all': len(cases),
                'open': len([item for item in cases if item[1] is None]),
                'done': len([item for item in cases if item[1] is not None]),
            }

        assert stats['open'] == len(open_tasks)
        assert stats['done'] == len(closed_tasks)
        assert stats == stats_repo

    with sql_service_context(session_factory) as session:

        session.remove_task(1)
        session.remove_task(2)
        session.remove_task(3)

        stats_repo = session.get_stats()

        with session_factory() as session:
            cases = session.execute(statement).all()

            stats = {
                'all': len(cases),
                'open': len([item for item in cases if item[1] is None]),
                'done': len([item for item in cases if item[1] is not None]),
            }

        assert stats == stats_repo