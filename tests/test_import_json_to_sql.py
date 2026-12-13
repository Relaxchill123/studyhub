import json
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError

from app.exceptions import StorageError
from app.DBase.session import create_session_factory
from app.DBase.models import Base, TaskRow
from app.storage import JsonStorage
from app.models import Task
from app.DBase.import_tasks import load_json_file, put_to_sqlite
from app.services import PlannerService

@pytest.fixture
def isolated_database(tmp_path):
    database_file = tmp_path / "session.db"
    url = f"sqlite:///{database_file.as_posix()}"
    engine = create_engine(url)
    session_factory = create_session_factory(engine)
    Base.metadata.create_all(engine)
    try:
        yield engine, session_factory, url
    finally:
        engine.dispose()

def test_correct_import(tmp_path, isolated_database):
    engine, session_factory, url = isolated_database
    path = tmp_path / 'data_path'
    dict_tasks = [
        {
            "id": 1,
            "title": "gsdf",
            "priority": 2,
            "is_done": True,
            "tags": ['sql', 'py']
        }
        ,
        {
            "id": 2,
            "title": "wertte",
            "priority": 4,
            "is_done": False
        }
    ]

    path.write_text(json.dumps(dict_tasks, ensure_ascii=False), encoding="utf-8")

    put_tasks = put_to_sqlite(source=load_json_file(source=path), target=url)
    tasks = [task for task in put_tasks]

    with session_factory() as session:
        for task in dict_tasks:
            db_task = session.get(TaskRow, task["id"])
            assert task["id"] == db_task.id
            assert task["title"] == db_task.title
            assert task["priority"] == db_task.priority
            assert task["is_done"] == db_task.is_done
            assert task.get("tags", []) == db_task.tags

    with session_factory() as session:
        ids_new_session = session.scalars(select(TaskRow.id)).all()
        
        assert [task.id for task in tasks] == ids_new_session

        for i in range(len(tasks)):
            dict_tags = dict_tasks[i]['tags'] if dict_tasks[i].get('tags') else []
            assert tasks[i].title == dict_tasks[i]['title']
            assert tasks[i].priority == dict_tasks[i]['priority']
            assert tasks[i].is_done == dict_tasks[i]['is_done']
            assert tasks[i].tags == dict_tags

def test_bad_json_import(tmp_path, isolated_database):
    engine, session_factory, url = isolated_database
    path = tmp_path / 'data_path'
    storage = JsonStorage(path)
    service = PlannerService(storage)
    dict_tasks = [
            {
                "id": 1,
                "title": "gsdf",
                "priority": 2,
                "is_done": True,
                "tags": ['sql', 'py']
            },
            {
                "id": 2,
                "title": "wertte",
                "priority": 4,
            }
        ]

    path.write_text(json.dumps(dict_tasks, ensure_ascii=False), encoding="utf-8")

    with session_factory() as session:
        with pytest.raises(Exception):
            put_to_sqlite(source=load_json_file(source=path), target=url)  

        assert session.scalars(select(TaskRow)).all() == []

def test_non_empty_target_import(tmp_path, isolated_database):
    engine, session_factory, url = isolated_database
    path = tmp_path / 'data_path'
    dict_tasks = [
        {
            "id": 1,
            "title": "gsdf",
            "priority": 2,
            "is_done": True,
            "tags": ['sql', 'py']
        },
        {
            "id": 2,
            "title": "wertte",
            "priority": 4,
            "is_done": False
        }
    ]

    path.write_text(json.dumps(dict_tasks, ensure_ascii=False), encoding="utf-8")
    
    with session_factory() as session:
        session.add(TaskRow(
                title="Выполнить практику 68.2",
                priority=5,
                is_done=False,
                tags=[],
                title_normalized='выполнить практику 68.2'
            ))

        task_id = session.scalars(select(TaskRow.id)).all()

        session.commit()

        with pytest.raises(ValueError):
            put_to_sqlite(source=load_json_file(source=path), target=url)

        assert session.scalars(select(TaskRow.id)).all() == task_id

def test_bad_path_source_import(tmp_path, isolated_database):
    engine, session_factory, url = isolated_database

    path = tmp_path / 'data_path'
    path.write_text(json.dumps([], ensure_ascii=False), encoding="utf-8")
    
    with pytest.raises(StorageError):
        put_to_sqlite(source=load_json_file(source=path), target=url)

def test_rollback(isolated_database):
    _, session_factory, url = isolated_database
    rows = [
        TaskRow(id=1, title="First", priority=2, is_done=False, tags=[], title_normalized="first"),
        TaskRow(id=2, title="Second", priority=6, is_done=False, tags=[], title_normalized="second"),
    ]
    with pytest.raises(IntegrityError):
        put_to_sqlite(source=rows, target=url)
    with session_factory() as session:
        assert session.scalars(select(TaskRow)).all() == []