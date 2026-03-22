from typing import List, Optional
from sqlalchemy.orm import Session
from od_matrix_app.repositories.base import BaseRepository
from od_matrix_app.database.models import CostMatrix

class CostMatrixRepository(BaseRepository[CostMatrix]):
    """
    Repository for CostMatrix entities.
    """
    def __init__(self, session: Session):
        super().__init__(CostMatrix, session)
        
    def get_by_project(self, project_id: int) -> List[CostMatrix]:
        """Get all cost matrices for a project."""
        return self._session.query(CostMatrix).filter(
            CostMatrix.project_id == project_id
        ).order_by(CostMatrix.created_at.desc()).all()
