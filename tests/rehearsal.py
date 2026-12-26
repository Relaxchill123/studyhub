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
db_path = os.environ.get("DATABASE_URL")
json_path = os.environ.get("JSON_PATH")

def test_api():
    print(app.state.settings.json_path)

    with TestClient(app) as client:
        response = client.get("/tasks/8")
        print(response.status_code)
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
        print("Строк в tasks:", count)

def test_import():
    try:
        put_to_sqlite(source=load_json_file(source=Path(json_path)), target=db_path)
    
        uri = Path(str(db_path).removeprefix("sqlite:///")).resolve().as_uri() + "?mode=ro"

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
        session_factory = create_session_factory(make_engine(db_path))
        with session_factory() as session:
            session.execute(delete(TaskRow))
            session.commit()