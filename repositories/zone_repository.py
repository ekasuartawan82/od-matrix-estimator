"""
repositories/zone_repository.py
Zone data access.
"""

import numpy as np
from typing import List, Optional, Dict, Any
from od_matrix_app.database.models import Zone
from .base import BaseRepository


class ZoneRepository(BaseRepository[Zone]):
    """Repository for Zone entities."""

    def __init__(self, session=None):
        super().__init__(Zone, session)

    def get_by_project(self, project_id: int) -> List[Zone]:
        """Get zones for project, ordered by zone_id."""
        return (
            self._session.query(Zone)
            .filter(Zone.project_id == project_id)
            .order_by(Zone.zone_id)
            .all()
        )

    def get_by_zone_number(self, project_id: int, zone_number: int) -> Optional[Zone]:
        """Get specific zone."""
        return (
            self._session.query(Zone)
            .filter(Zone.project_id == project_id, Zone.zone_id == zone_number)
            .first()
        )

    def get_productions_vector(self, project_id: int) -> np.ndarray:
        """Return productions as 1D NumPy array."""
        zones = self.get_by_project(project_id)
        return np.array([z.production for z in zones])

    def get_attractions_vector(self, project_id: int) -> np.ndarray:
        """Return attractions as 1D NumPy array."""
        zones = self.get_by_project(project_id)
        return np.array([z.attraction for z in zones])

    def update_productions_attractions(
        self, project_id: int, P: np.ndarray, A: np.ndarray
    ):
        """Bulk update P and A values."""
        zones = self.get_by_project(project_id)
        if len(zones) != len(P) or len(zones) != len(A):
            raise ValueError("Vector length mismatch")

        for i, zone in enumerate(zones):
            zone.production = float(P[i])
            zone.attraction = float(A[i])
            self._session.add(zone)  # Mark dirty

        # Flush or Commit? BaseRepo doesn't auto commit everywhere, usually responsibility of UoW or caller.
        # But `update` method in BaseRepo flushes.
        self._session.flush()

    def validate_balance(
        self, project_id: int, tolerance: float = 0.05
    ) -> Dict[str, Any]:
        """Check if total P matches total A."""
        zones = self.get_by_project(project_id)
        total_p = sum(z.production for z in zones)
        total_a = sum(z.attraction for z in zones)

        diff = abs(total_p - total_a)
        balanced = False
        if total_p > 0:
            balanced = (diff / total_p) <= tolerance

        return {
            "total_production": total_p,
            "total_attraction": total_a,
            "difference": diff,
            "balanced": balanced,
            "tolerance_used": tolerance,
        }
