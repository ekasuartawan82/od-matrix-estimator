"""
repositories/base.py
Base Repository implementing generic CRUD operations.
"""

import logging
from typing import Type, TypeVar, Generic, List, Optional
from sqlalchemy.orm import Session
from od_matrix_app.database.base import get_session

T = TypeVar("T")
logger = logging.getLogger(__name__)


class BaseRepository(Generic[T]):
    """
    Generic repository pattern implementation.
    T is the SQLAlchemy model class.
    """

    def __init__(self, model_class: Type[T], session: Optional[Session] = None):
        self.model_class = model_class
        # If no session provided, create one. Ideally, UnitOfWork provides the session.
        self._session = session if session else get_session()

    def get_by_id(self, id: int) -> Optional[T]:
        """Get entity by primary key."""
        return (
            self._session.query(self.model_class)
            .filter(self.model_class.id == id)
            .first()
        )

    def get_all(self) -> List[T]:
        """Get all entities."""
        return self._session.query(self.model_class).all()

    def add(self, entity: T) -> T:
        """Add and flush entity."""
        try:
            self._session.add(entity)
            self._session.flush()  # Flush to get ID if autoincrement
            self._session.refresh(entity)
            return entity
        except Exception as e:
            logger.error(f"Error adding entity {entity}: {e}")
            self._session.rollback()
            raise e

    def update(self, entity: T) -> T:
        """Update entity (merge)."""
        try:
            entity = self._session.merge(entity)
            self._session.flush()
            return entity
        except Exception as e:
            logger.error(f"Error updating entity {entity}: {e}")
            self._session.rollback()
            raise e

    def delete(self, entity: T):
        """Delete entity."""
        try:
            self._session.delete(entity)
            self._session.flush()
        except Exception as e:
            logger.error(f"Error deleting entity {entity}: {e}")
            self._session.rollback()
            raise e

    def commit(self):
        """Commit transaction."""
        self._session.commit()

    def rollback(self):
        """Rollback transaction."""
        self._session.rollback()
