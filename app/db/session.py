"""Connexion à PostgreSQL avec le rôle applicatif défini par DATABASE_URL."""

from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import get_settings


@lru_cache
def get_session_factory():
    database_url = get_settings().database_url
    if database_url is None:
        raise RuntimeError("DATABASE_URL n'est pas défini")
    engine = create_engine(database_url.get_secret_value(), pool_pre_ping=True)
    return sessionmaker(bind=engine)


def get_session():
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
