from typing import List, Optional
from sqlalchemy.orm import Session
from od_matrix_app.repositories.base import BaseRepository
from od_matrix_app.database.models import TrafficCount

class TrafficCountRepository(BaseRepository[TrafficCount]):
    """
    Repository for TrafficCount entities.
    """
    def __init__(self, session: Session):
        super().__init__(TrafficCount, session)
        
    def get_by_project(self, project_id: int) -> List[TrafficCount]:
        """Get all traffic counts for a project."""
        from sqlalchemy.orm import joinedload
        return self._session.query(TrafficCount).options(
            joinedload(TrafficCount.link)
        ).filter(
            TrafficCount.project_id == project_id
        ).all()
