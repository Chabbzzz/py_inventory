"""Small synchronous SQLAlchemy session helper for the local PyMySQL database."""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from reflex.config import get_config

engine = create_engine(get_config().db_url, pool_pre_ping=True, pool_recycle=1800)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
