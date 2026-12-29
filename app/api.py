from fastapi import FastAPI, Depends
from app.main import build_service
from app.routers.tasks.router import router
from app.core.config import load_settings
from app.core.dependencies import PlannerDep
from app.services import PlannerService
from app.routers.preferences.router import router as preferences_router
from contextlib import asynccontextmanager
from app.DBase.engine import make_engine
from app.DBase.session import create_session_factory

@asynccontextmanager
async def lifespan(app):
    engine = make_engine(settings.database_url)
    previous = getattr(app.state, "session_factory", None)
    try:
        app.state.session_factory = create_session_factory(engine)
        yield
    finally:
        app.state.session_factory = previous
        engine.dispose()
        
settings = load_settings()
app = FastAPI(title=settings.app_name, lifespan=lifespan)
# app.state.planner = build_service(settings=settings)
app.state.settings = settings

app.include_router(router)
app.include_router(preferences_router)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/stats")
def stats(planner: PlannerDep):
    stats = planner.get_stats()
    return {
        'total': stats['all'],
        'open': stats['open'],
        'done': stats['done'],
    }