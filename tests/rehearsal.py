from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker
from pathlib import Path
from contextlib import closing
import sqlite3
from dotenv import load_dotenv
import os
import json

from sqlalchemy.orm import sessionmaker

from app.api import app
from app.core.dependencies import get_planner
from app.DBase.models import Base, TaskRow
from app.DBase.engine import make_engine
from app.DBase.session import create_session_factory
from app.main import sql_service_context
from app.main import run
from app.DBase.import_tasks import load_json_file, put_to_sqlite


load_dotenv()
db_url = os.environ.get("DATABASE_URL")
json_path = os.environ.get("JSON_PATH")

def test_api():
    print(app.state.settings.json_path)

    with TestClient(app) as client:
        response = client.get("/tasks/8")
        assert response.status_code == 200
        assert response.json()["title"] == "Обычная отметка"

def test_empty():
    path = Path("data/rehearsal/trial.sqlite3").resolve()
    uri = path.as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        tables = db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
        assert ("tasks",) in tables, "Нет таблицы tasks"
        count = db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        print("\nСтрок в tasks:", count)

def test_import():
    try:
        put_to_sqlite(source=load_json_file(source=Path(json_path)), target=db_url)
    
        uri = Path(str(db_url).removeprefix("sqlite:///")).resolve().as_uri() + "?mode=ro"

        with closing(sqlite3.connect(uri, uri=True)) as db:
            sql_rows = db.execute("SELECT * FROM tasks").fetchall()

        with Path(json_path).open('r', encoding='utf-8') as file:
            data = json.load(file)

            for task in data:
                task_id = task["id"]

                for sql_task in sql_rows:
                    if sql_task[0] == task_id:
                        assert sql_task[1] == task["title"]
                        assert sql_task[2] == task["priority"]
                        assert sql_task[3] == 0 if not task["is_done"] else True
                        # assert sql_task[4] == task["tags"]
                        assert sql_task[5] == task["title"].lower()

    finally:
        session_factory = create_session_factory(make_engine(db_url))
        with session_factory() as session:
            session.execute(delete(TaskRow))
            session.commit()

def test_clear_db(): 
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

def test_menu(monkeypatch, capsys):
    # Сверим DATABASE_URL и JSON_PATH с первым запуском - У нас это переменные json_path 
    # и db_url, они объвлены вначале, что с чем мне нужно сравнить?

    session_factory = sessionmaker(make_engine(db_url))

    global response_task_id
    answers = iter(["3", "1", "9"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    run(None, context_factory=lambda: sql_service_context(session_factory))

    assert "1. Купить мел" in capsys.readouterr().out 