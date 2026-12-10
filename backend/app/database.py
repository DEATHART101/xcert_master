"""
Database configuration and session management
"""
from sqlalchemy import create_engine
from sqlalchemy import inspect, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from typing import Generator

from app.config import settings


# Create engine
engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {},
    echo=settings.DEBUG
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """
    Dependency to get database session

    Yields:
        Database session
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """
    Initialize database - create all tables
    """
    # Import all models to ensure they are registered
    from app.models import certificate, dns_provider, listener, acme_account, certificate_log

    Base.metadata.create_all(bind=engine)

    # Lightweight schema migration for existing SQLite deployments.
    inspector = inspect(engine)
    if "listeners" in inspector.get_table_names():
        existing_columns = {column["name"] for column in inspector.get_columns("listeners")}
        listener_columns = {
            "cloud_secret_id": "TEXT",
            "cloud_secret_key": "TEXT",
            "cdn_domains": "TEXT",
        }
        with engine.begin() as connection:
            for column_name, column_type in listener_columns.items():
                if column_name not in existing_columns:
                    connection.execute(text(f"ALTER TABLE listeners ADD COLUMN {column_name} {column_type}"))
