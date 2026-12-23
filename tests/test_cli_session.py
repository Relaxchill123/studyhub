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
from app.main import run
from tests.test_session_for_http_and_cli import TrackingSession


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


def test_filters_sql_repo(sql_database, monkeypatch, capsys):
    engine, session_factory = sql_database

    with session_factory() as session:
        session.add(TaskRow(
            id=12,
            title="Проверить почту", 
            priority=2, is_done=False, 
            tags=[], 
            title_normalized='отчёт 10% ноябрь'
            )
        )

        session.commit()

    count_sessions = 0
    count_calls = 0

    answers = iter(["3", "12", "з"," 3 ", "404", "33", "9"])

    sessions = []
    tracking = sessionmaker(bind=engine, class_=TrackingSession)

    def tracked_session():
        session = tracking()
        sessions.append(session)
        return session

    def context_factory():
        nonlocal count_sessions
        count_sessions += 1
        return sql_service_context(tracked_session)

    def fake_input(a):
        nonlocal count_calls
        if a == "\nВыберите пункт меню: ":
            count_calls += 1
            if sessions:
                assert sessions[-1].was_closed

        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)
    run(None, context_factory=context_factory)

    assert count_calls == 5
    assert count_sessions == 2

    assert sessions[0] is not sessions[1]
    output = capsys.readouterr().out
    assert "12. Проверить почту" in output
    assert "Выберите пункт меню корректно" in output
    assert "Переданной задачи нет" in output

    answers = iter(["3", "12", "3", "404"])

    def test_print(message):
        if "Переданной задачи нет" in str(message):
            assert not sessions[-1].was_closed  # Пока открыта
            raise RuntimeError("Сбой вывода")
        print(message)

        # Временно подменяем print, как раньше подменяли input
        monkeypatch.setattr("app.main.print", test_print, raising=False)

        # Ждём нашу ошибку при втором поиске
        with pytest.raises(RuntimeError, match="Сбой вывода"):
            run(None, context_factory=context_factory)

        assert sessions[-1].was_closed  # После ошибки закрыта
        assert "12. Проверить почту" in capsys.readouterr().out