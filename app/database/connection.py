"""Create SQLAlchemy's engine and session factory from environment settings."""

import os

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import Session, sessionmaker

load_dotenv()


def get_database_url() -> URL | str:
    """Use Render's connection string or build a local URL from POSTGRES_* vars."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if database_url:
        # Render provides postgresql://, while SQLAlchemy 2.1 otherwise defaults
        # to psycopg 3. This project installs psycopg2-binary.
        if database_url.startswith("postgres://"):
            return database_url.replace("postgres://", "postgresql+psycopg2://", 1)
        if database_url.startswith("postgresql://"):
            return database_url.replace("postgresql://", "postgresql+psycopg2://", 1)
        return database_url

    return URL.create(
        drivername="postgresql+psycopg2",
        username=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", "postgres"),
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "ai_news_aggregator"),
    )


engine = create_engine(get_database_url(), pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Session:
    """Open a database session. Callers are responsible for closing it."""
    return SessionLocal()
