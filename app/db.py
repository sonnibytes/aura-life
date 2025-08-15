from __future__ import annotations
from sqlmodel import SQLModel, Session, create_engine

DB_URL = "sqlite:///./aura.sqlite"
engine = create_engine(DB_URL, connect_args={"check_same_thread": False})


def create_db_and_tables():
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session
