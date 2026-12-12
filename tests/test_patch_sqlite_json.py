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
    return build_service(repository=repository, write_scope=db.begin)


def test_get_task_via_sql(sql_database, test_service):
    engine, session_factory = sql_database

    # with session_factory() as session:

    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_planner] = get_sql_planner

    client = TestClient(app)

    post_response = test_service.post(
        "/tasks",
        json={"title": "Проверить кабель", "priority": 4}
    )

    task_id = post_response.json()["id"]

    put_response = test_service.put(
        f"/tasks/{task_id}",
        json={"title": "Заменить кабель", "priority": 5, "is_done": True}
    )

    task_id = put_response.json()["id"]

    assert put_response.status_code == 200
    assert put_response.json()["is_done"] == True

    test_service.patch(
        f"/tasks/{task_id}",
        json={"title": None, "is_done": False}
    )

    get_response = test_service.get(
        f"/tasks/{task_id}"
    )

    assert get_response.json()["is_done"] == False
    assert get_response.json()["title"] == post_response.json()["title"]
    assert get_response.json()["title"] == post_response.json()["priority"]
    
    print(
        "-----------------\n",
        put_response.json(),
        "\n",
        # put_response.json()["id"]
    )

    # try:
    #     with session_factory() as session:
    #         get_response = test_service.get(
    #                 f"/tasks/{post_response.json()["id"]}",
    #             )
            
    #         print("-------before patch----------\n", get_response.json())
    
    #         test_service.patch(
    #             f"/tasks/{post_response.json()["id"]}",
    #             json={"is_done": True, "title": None},
    #         )
    
    #         get_response = test_service.get(
    #                     f"/tasks/{post_response.json()["id"]}",
    #                 )
    
    #         print("-------after patch----------\n", get_response.json())
        
    # finally:
    #     app.dependency_overrides.clear()
    #     app.dependency_overrides.update(original_overrides)
    

    #     # patch_responce = test_service.patch(
    #     #     f"/tasks/{post_response.json()["id"]}",
    #     #     json={"is_done": False, "title": None},
    #     # )

    #     # print("-----------------\n", patch_responce.json())