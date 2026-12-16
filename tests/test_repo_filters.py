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

def test_asd(sql_database):
    engine, session_factory = sql_database
    
    # with session_factory() as session:

    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_planner] = get_sql_planner

    client = TestClient(app)
    
    with sql_service_context(session_factory) as session:
        first_task = session.add_task(title="Проверить АРХИВ", priority=2)
        second_task = session.add_task(title="Сдать КЛЮЧИ", priority=4)

    # with session_factory() as session:
    #     new_session_first_task = session.select()
    #     print(new_session_first_task)
        # new_session_second_task = session.get(TaskRow, second_task.id)

        # new_session_first_task.tags = ["бумаги"]
        # new_session_second_task.tags = ["срок", "офис"]

        # session.commit()

    with sql_service_context(session_factory) as session:
        session.patch_task(second_task.id, is_done=True)
        print(session.select_tasks(is_done=False))
        

    # with sql_service_context(session_factory) as session:
    #     session.mark_done_tasks(second_task.id)

    # with session_factory() as session:
    #     first_task_after = session.get(TaskRow, first_task.id)
    #     second_task_after = session.get(TaskRow, second_task.id)
    #     assert second_task_after.is_done == True
    #     assert session.get(TaskRow, 3) == None

    # with sql_service_context(session_factory) as session:
    #     third_task = session.add_task(title="Проба удаления", priority=3)

    #     third_task.tags = ["проба"] # В задании сказано (72.1, шаг 2):
    #     # "По её новому id добавим метку «проба» так же, как в начале занятия"
    #     # У нас, на данный функционал добавления тэгов реализован только для 
    #     # json (app.storage функция add_tags), нужно реализовать такой же функционал 
    #     # для sql?

    #     session.patch_task(third_task.id, is_done=True) # В задании сказано (72.1, шаг 2):: 
    #     # добавим временный print с узнаваемой меткой в начало SqlTaskRepository.update
    #     # Хотелось бы уточнить, правильно но ли то, что мы закрываем задачи с помощью patch_task?
    #     # Для закрытия задач реализован метод mark_done_task

    # with sql_service_context(session_factory) as session:
    #     session.patch_task(second_task.id, is_done=True)

    # with sql_service_context(session_factory) as session:
    #     session.remove_task(task_id=third_task.id)

    #     with pytest.raises(TaskNotFoundError):
    #         session.get_task(third_task.id)
        

    # with sql_service_context(session_factory) as session:
    #     with pytest.raises(TaskNotFoundError):
    #         session.remove_task(5)

    # with session_factory() as session:
    #     get_second_task = session.get(TaskRow, second_task.id)

    # with sql_service_context(session_factory) as session:
    #     session.remove_task(second_task.id) # В задании сказано (72.1, шаг 4):
    #     # "откроем новую Session и перечитаем обе строки" сейчас мой метод remove_task
    #     # в service.py возвращает str, а не Task. Поэтому не понимаю, что значит "перечитаем"

    # with session_factory() as session:
    #     assert session.get(TaskRow, second_task.id) == None

    #     data = session.get(TaskRow, first_task.id)
    #     assert data.id == first_task_after.id
    #     assert data.title == first_task_after.title
    #     assert data.priority == first_task_after.priority
    #     assert data.is_done == first_task_after.is_done
    #     assert data.tags == first_task_after.tags
    #     assert data.title_normalized == first_task_after.title_normalized