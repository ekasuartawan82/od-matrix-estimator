"""
repositories/project_repository.py
Project-specific data access.
"""

from typing import List, Optional
from od_matrix_app.database.models import Project
from .base import BaseRepository


class ProjectRepository(BaseRepository[Project]):
    """Repository for Project entities."""

    def __init__(self, session=None):
        super().__init__(Project, session)

    def get_by_name(self, name: str) -> Optional[Project]:
        """Get project by exact name."""
        return self._session.query(Project).filter(Project.name == name).first()

    def search_by_name(self, pattern: str) -> List[Project]:
        """Search projects by name pattern (SQL LIKE)."""
        return (
            self._session.query(Project).filter(Project.name.like(f"%{pattern}%")).all()
        )

    def get_by_status(self, status: str) -> List[Project]:
        """Get projects by status (requires 'status' column on Project)."""
        # Note: Project model didn't have 'status' in Day 2 spec explicitly,
        # but instructions imply it. I should assume it might be missing or added.
        # Let's assume description or I need to add status.
        # Wait, the instruction 'Example Workflow' in Day 10 sets status='calibrated'.
        # I should probably add 'status' column to Project model if missing, or use description.
        # But for now, let's implement validation check or just try access.
        # Based on my Implementation of Project model:
        # name, location, description, created_at, updated_at.
        # MISSING 'status'.

        # I will UPDATE Project model first to add 'status'.
        # But I'll write the Repo assuming it exists for now,
        # and do a quick fix on models.py in next step.
        return self._session.query(Project).filter(Project.status == status).all()

    def update_status(self, project_id: int, new_status: str) -> Optional[Project]:
        """Update project status."""
        project = self.get_by_id(project_id)
        if project:
            if new_status not in ["draft", "calibrated", "archived"]:
                raise ValueError(f"Invalid status: {new_status}")
            project.status = new_status
            self._session.commit()  # Or flush? BaseRepo does flush on add/update but here we modify attribute.
            return project
        return None

    def get_recent(self, limit: int = 5) -> List[Project]:
        """Get most recently updated projects."""
        return (
            self._session.query(Project)
            .order_by(Project.updated_at.desc())
            .limit(limit)
            .all()
        )
