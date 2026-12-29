from collections.abc import Iterator
from functools import cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.settings import database_url


@cache
def engine() -> Engine:
    return create_engine(
        database_url(),
        # Neon closes connections when it goes to sleep, so check before using one.
        pool_pre_ping=True,
        pool_size=2,
        # Prepared statements do not work through Neon's connection pooler.
        connect_args={"prepare_threshold": None, "connect_timeout": 15},
    )


def get_session() -> Iterator[Session]:
    with Session(engine()) as session:
        yield session


Database = Annotated[Session, Depends(get_session)]
