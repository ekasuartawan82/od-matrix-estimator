
import logging
from typing import List, Optional, Dict
from sqlalchemy.exc import IntegrityError
from sqlalchemy import update
from od_matrix_app.repositories.base import BaseRepository
from od_matrix_app.database.models import ForecastScenario

logger = logging.getLogger(__name__)

class ForecastScenarioRepository(BaseRepository[ForecastScenario]):
    """Repository for managing Forecast Scenarios."""
    
    def __init__(self, session):
        super().__init__(ForecastScenario, session)

    def try_lock_for_execution(self, scenario_id: int) -> bool:
        """
        Atomically transition scenario to 'running' status.
        Returns True if successful, False if already running.
        
        This prevents double-execution via optimistic locking.
        Uses flush() to stage the change within the current transaction.
        The caller (UnitOfWork) must commit.
        """
        result = self._session.execute(
            update(ForecastScenario)
            .where(
                ForecastScenario.id == scenario_id,
                ForecastScenario.status.in_(['draft', 'error', 'created'])
            )
            .values(status='running')
        )
        self._session.flush()
        return result.rowcount > 0

    def get_by_project(self, project_id: int) -> List[ForecastScenario]:
        """Get all scenarios for a project."""
        return (
            self._session.query(ForecastScenario)
            .filter(ForecastScenario.project_id == project_id)
            .order_by(ForecastScenario.created_at.desc())
            .all()
        )
        
    def get_by_status(self, project_id: int, status: str) -> List[ForecastScenario]:
        """Get scenarios by status."""
        return (
            self._session.query(ForecastScenario)
            .filter(
                ForecastScenario.project_id == project_id,
                ForecastScenario.status == status
            )
            .all()
        )
        
    def update_beta(self, scenario_id: int, beta: float, source: str) -> Optional[ForecastScenario]:
        """
        Update beta value using correct checking method logic.
        WARNING: Do NOT update beta via direct generic update()!
        """
        scenario = self.get_by_id(scenario_id)
        if not scenario:
            raise ValueError(f"Scenario with ID {scenario_id} not found")
            
        scenario.set_beta(beta, source)
        self._session.add(scenario)
        self._session.flush()
        return scenario
        
    def mark_completed(self, scenario_id: int) -> Optional[ForecastScenario]:
        """Mark status as completed."""
        scenario = self.get_by_id(scenario_id)
        if scenario:
            scenario.status = "completed"
            self._session.add(scenario)
            self._session.flush()
        return scenario

    def update_status(self, scenario_id: int, status: str):
        """Update status helper."""
        scenario = self.get_by_id(scenario_id)
        if scenario:
            scenario.status = status
            self._session.add(scenario)
            self._session.flush()
