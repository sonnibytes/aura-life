from __future__ import annotations
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase, scoped_session

DB_URL = "sqlite:///./aura.sqlite"
engine = create_engine(DB_URL, connect_args={"check_same_thread": False}, future=True)

class Base(DeclarativeBase):
    pass


SessionLocal = scoped_session(sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True))

def get_session():
    # FastAPI dependency
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
