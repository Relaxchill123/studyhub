from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker
from pathlib import Path
from contextlib import closing
import sqlite3
from dotenv import load_dotenv
import os
import json
import pytest

from sqlalchemy.orm import sessionmaker

from app.api import app
from app.core.dependencies import get_planner
from app.DBase.models import Base, TaskRow
from app.DBase.engine import make_engine
from app.DBase.session import create_session_factory
from app.main import sql_service_context
from app.main import run
from app.DBase.import_tasks import load_json_file, put_to_sqlite
from app.models import Task


load_dotenv()
db_url = os.environ.get("DATABASE_URL")
json_path = os.environ.get("JSON_PATH")

def test_api():
    with TestClient(app) as client:
        response = client.get("/tasks/8")
        assert response.status_code == 200
        assert response.json()["title"] == "Обычная отметка"

def test_empty():
    uri = Path(str(db_url).removeprefix("sqlite:///")).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        tables = db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
        assert ("tasks",) in tables, "Нет таблицы tasks"
        count = db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        assert count == 0
        print("\nСтрок в tasks:", count)

def test_import():
    def compare(filename, folder='rehearsal'):
        uri = Path(str(db_url).removeprefix("sqlite:///")).resolve().as_uri() + "?mode=ro"

        with closing(sqlite3.connect(uri, uri=True)) as db:
            sql_rows = db.execute("SELECT * FROM tasks").fetchall()

        with (Path(__file__).resolve().parents[1] / "data" / folder / filename).open('r', encoding='utf-8') as file:
            data = json.load(file)

        assert {task["id"] for task in data} == {sql_task[0] for sql_task in sql_rows}
    
        for task in data:
            task_id = task["id"] 
            for sql_task in sql_rows:
                if sql_task[0] == task_id:
                    assert sql_task[1] == task["title"]
                    assert sql_task[2] == task["priority"]
                    assert sql_task[3] == 0 if not task["is_done"] else 1
                    assert json.loads(sql_task[4]) == task.get("tags", [])
                    assert sql_task[5] == task["title"].lower()

    compare("tasks.json", "cutover")

    
    with pytest.raises(AssertionError) as e:
        compare("minus8.json", "cutover")

    assert "17, 24" in str(e.value)

def test_clear(): 
    ''' Функция для очистки trial.sqlite3'''
    session_factory = create_session_factory(make_engine(db_url))
    with session_factory() as session:
        session.execute(delete(TaskRow))
        session.commit()

def test_create():
    engine = make_engine(db_url)
    sessions = sessionmaker(bind=engine)

    def open_tasks():
        return sql_service_context(sessions)

    def temporary_service():
        with open_tasks() as service:
            yield service

    previous = app.dependency_overrides.copy()
    try:
        app.dependency_overrides[get_planner] = temporary_service
        print(json_path, db_url)
        with TestClient(app) as client:
            data = {"title": "Купить мел", "priority": 2}
            response = client.post("/tasks", json=data)
            # response_task_id = response.json()["id"]
            assert response.status_code == 201
            print(db_url, response.status_code, response.json())
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)

def test_files():
    def get_json_path(filename):
        return Path(__file__).resolve().parents[1] / "data" / "rehearsal" / filename

    assert get_json_path('import-source.json').read_bytes() == get_json_path('import-source.json.bak').read_bytes()
    assert get_json_path('routine.json').read_bytes() == get_json_path('routine.json.bak').read_bytes()

def test_menu():
    print(json_path, db_url)
    session_factory = sessionmaker(make_engine(db_url, echo=True))
    run(None, context_factory=lambda: sql_service_context(session_factory))

def test_return():
    app
    with TestClient(app) as client:
        firts_response = client.get("/tasks/8")
        second_response = client.get("/tasks/25")
        assert firts_response.status_code == 200
        assert firts_response.json()["title"] == "Обычная отметка"
        assert second_response.status_code == 404

def test_priority():
    def get_json_path(filename):
            return Path(__file__).resolve().parents[1] / "data" / "rehearsal" / filename
    
    assert get_json_path('routine.json').read_bytes() == get_json_path('routine.json.bak').read_bytes()

    with TestClient(app) as client:
        task_after = Task.task_from_dict(client.get("/tasks/8").json())

        get_response = client.get("/tasks/17")

        assert get_response.json()["priority"] == 3

        patch_response = client.patch(
            "/tasks/17",
            json={"priority": 4}
        )

        assert patch_response.status_code == 200

        get_8_response = Task.task_from_dict(client.get("/tasks/8").json())
        get_17_response = client.get("/tasks/17")   

        assert get_17_response.json()["priority"] == 4 
        assert get_8_response.title == task_after.title
        assert get_8_response.priority == task_after.priority
        assert get_8_response.is_done == task_after.is_done
        assert get_8_response.tags == task_after.tags

def test_archive():
    def get_json_path(filename, folder="rehearsal"):
        return Path(__file__).resolve().parents[1] / "data" / folder / filename
        
    assert get_json_path('routine.json').read_bytes() == get_json_path('tasks.json', 'cutover').read_bytes()
    assert get_json_path('routine.json').read_bytes() != get_json_path('routine.json.bak').read_bytes()

def test_put():
    path = Path("data/cutover/tasks.json")
    put_to_sqlite(source=load_json_file(source=path), target=db_url)
        
def test_changed():
    response = check_task_17()
        
    assert response.status_code == 200
    assert response.json()["is_done"] == True

    with (Path(__file__).resolve().parents[1] / "data" / "cutover" / "tasks.json").open('r', encoding='utf-8') as file:
        data = json.load(file)

    assert data[0].get("id") == 17
    assert data[0].get("is_done") == False

def test_read_sql():
    response = check_task_17()
    assert response.status_code == 200
    assert response.json()["is_done"] == True

def check_task_17():
    with TestClient(app) as client:
        response = client.get("/tasks/17")
        assert response.status_code == 200
        return response

if __name__ == "__main__":
    path = Path("data/cutover/tasks.json")
    put_to_sqlite(source=load_json_file(source=path), target=db_url)