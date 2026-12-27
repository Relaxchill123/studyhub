import pytest
from fastapi.testclient import TestClient
from fastapi import Depends
from sqlalchemy import text, delete
from sqlalchemy.orm import Session, sessionmaker
from contextlib import contextmanager
from pathlib import Path
from contextlib import closing
import sqlite3
from dotenv import load_dotenv
import os
import json

from app.api import app
from app.core.dependencies import get_db, get_planner, get_settings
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
from app.core.config import Settings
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
            response_task_id = response.json()["id"]
            assert response.status_code == 201
            print(db_url, response.status_code, response.json())
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)

def test_files():
    def get_json_path(filename):
        return Path(__file__).resolve().parents[1] / "data" / "rehearsal" / filename

    with Path(get_json_path('import-source.json')).open('r', encoding='utf-8') as file:
        import_source_data = json.load(file)

    with Path(get_json_path('import-source.json.bak')).open('r', encoding='utf-8') as file:
        import_source_data_bak = json.load(file)

    with Path(get_json_path('routine.json')).open('r', encoding='utf-8') as file:
        routine_data = json.load(file)

    with Path(get_json_path('routine.json.bak')).open('r', encoding='utf-8') as file:
        routine_data_bak = json.load(file)


    assert import_source_data == import_source_data_bak
    assert routine_data == routine_data_bak

    assert