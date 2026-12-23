from sqlalchemy import create_engine
from sqlalchemy.engine import Engine


def make_engine(database_url: str, echo=False) -> Engine:
    return create_engine(url=database_url, echo=echo)