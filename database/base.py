"""
database/base.py
Database configuration and session management.
"""

import logging
from typing import Generator
from contextlib import contextmanager
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, scoped_session, Session, declarative_base
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)

# Create Declarative Base for models
Base = declarative_base()


@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Enable foreign keys for SQLite."""
    # Check if connection is SQLite
    # dbapi_connection is technically the raw driver connection (e.g. sqlite3.Connection)
    # Checking class name is a safe generic way without importing sqlite3 directly
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    except:
        # Not SQLite or doesn't support PRAGMA
        pass
    cursor.close()


class DatabaseManager:
    """
    Singleton for database connection management.
    Handles engine creation and session factory.
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DatabaseManager, cls).__new__(cls)
            cls._instance.engine = None
            cls._instance.SessionLocal = None
        return cls._instance

    def initialize(self, database_url: str, echo: bool = False):
        """Initialize the database engine."""
        if self.engine is not None:
            logger.warning("Database already initialized.")
            return

        logger.info(f"Initializing database at: {database_url}")

        self.engine = create_engine(
            database_url,
            echo=echo,
            connect_args=(
                {"check_same_thread": False} if "sqlite" in database_url else {}
            ),
        )
        logger.info(f"[FORENSIC] Database initialized at: {database_url} | Engine: {id(self.engine)}")

        self.SessionLocal = scoped_session(
            sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        )

    def create_tables(self):
        """Create all tables defined in Base metadata."""
        if self.engine is None:
            raise RuntimeError("Database not initialized. Call initialize() first.")
        Base.metadata.create_all(bind=self.engine)

    def get_session(self):
        """Get a new session instance."""
        if self.SessionLocal is None:
            raise RuntimeError("Database not initialized. Call initialize() first.")
        return self.SessionLocal()


# Global Manager Instance
db_manager = DatabaseManager()


def init_database(db_path: str = "od_matrix.db", echo: bool = False):
    """Helper to initialize the global database manager."""
    db_url = f"sqlite:///{db_path}" if not db_path.startswith("sqlite") else db_path
    db_manager.initialize(db_url, echo=echo)


@contextmanager
def get_db() -> Generator[Session, None, None]:
    """
    Context manager for database sessions.
    Usage:
        with get_db() as db:
            db.query(...)
    """
    if db_manager.SessionLocal is None:
        raise RuntimeError("Database not initialized. Call init_database() first.")

    session = db_manager.SessionLocal()
    try:
        yield session
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def get_session() -> Session:
    """Directly get a session (useful for dependency injection or manual handling)."""
    if db_manager.SessionLocal is None:
        raise RuntimeError("Database not initialized. Call init_database() first.")
    return db_manager.SessionLocal()
