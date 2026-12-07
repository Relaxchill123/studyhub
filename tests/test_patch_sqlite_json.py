import pytest
from fastapi.testclient import TestClient
from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from contextlib import contextmanager

from app.api import app
from app.core.dependencies import get_db, get_planner
from app.DBase.models import Base, TaskRow
from app.DBase.session import create_session_factory
from app.main import build_service
from app.DBase.repositories import SqlTaskRepository
from app.main import sql_service_context


@pytest.fixture
def sql_database(tmp_path):
    database_file = tmp_path / "test.db"
    engine = create_engine(f"sqlite:///{database_file.as_posix()}")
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
    return build_service(repository=repository)


def test_get_task_via_sql(sql_database, test_service):
    engine, session_factory = sql_database

    with session_factory() as session:
        post_response = test_service.post(
            "/tasks",
            json={"title": "Изучить pytest", "priority": 3}
        )

        # print("-----------------\n", post_response.json(), "\n", post_response.json()["id"])

    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_planner] = get_sql_planner


    try:
        with session_factory() as session:
            get_response = test_service.get(
                    f"/tasks/{post_response.json()["id"]}",
                )
            
            print("-------before patch----------\n", get_response.json())
    
            test_service.patch(
                f"/tasks/{post_response.json()["id"]}",
                json={"is_done": True, "title": None},
            )
    
            get_response = test_service.get(
                        f"/tasks/{post_response.json()["id"]}",
                    )
    
            print("-------after patch----------\n", get_response.json())
        
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(original_overrides)
    

        # patch_responce = test_service.patch(
        #     f"/tasks/{post_response.json()["id"]}",
        #     json={"is_done": False, "title": None},
        # )

        # print("-----------------\n", patch_responce.json())