
import logging
from typing import List, Optional, Dict
from od_matrix_app.repositories.base import BaseRepository
from od_matrix_app.database.models import (
    ForecastScenario, 
    ZoneGrowthFactor,
    ForecastResult,
    ScenarioComparison,
    ComparisonAlert
)
from sqlalchemy.exc import IntegrityError

logger = logging.getLogger(__name__)

class ForecastScenarioRepository(BaseRepository[ForecastScenario]):
    """Repository for managing Forecast Scenarios."""
    
    def __init__(self, session):
        super().__init__(ForecastScenario, session)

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


class ZoneGrowthFactorRepository(BaseRepository[ZoneGrowthFactor]):
    """
    Repository for Zone Growth Factors.
    Handles bulk inserts optimized for performance.
    """
    
    def __init__(self, session):
        super().__init__(ZoneGrowthFactor, session)
        
    def get_by_scenario(self, scenario_id: int) -> List[ZoneGrowthFactor]:
        """Get all growth factors for a scenario."""
        return (
            self._session.query(ZoneGrowthFactor)
            .filter(ZoneGrowthFactor.scenario_id == scenario_id)
            .order_by(ZoneGrowthFactor.zone_id)
            .all()
        )
        
    def bulk_upsert(self, scenario_id: int, factors: List[Dict]):
        """
        Bulk upsert factors.
        factors: List of dicts with keys: 'zone_id', 'production_factor', 'attraction_factor', etc.
        Existing records for (scenario_id, zone_id) will be deleted first (simplest strategy).
        """
        if not factors:
            return
            
        # Validate input
        zone_ids_seen = set()
        for f in factors:
            if 'zone_id' not in f:
                raise ValueError("Factor missing required 'zone_id' key")
            if f['zone_id'] in zone_ids_seen:
                raise ValueError(f"Duplicate zone_id {f['zone_id']} in factors")
            zone_ids_seen.add(f['zone_id'])
            
        # 1. Delete existing for this scenario
        self._session.query(ZoneGrowthFactor).filter(
            ZoneGrowthFactor.scenario_id == scenario_id
        ).delete()
        
        # 2. Bulk insert new
        mappings = []
        for f in factors:
            mappings.append({
                "scenario_id": scenario_id,
                "zone_id": f['zone_id'],
                "production_factor": f.get('production_factor', 1.0),
                "attraction_factor": f.get('attraction_factor', 1.0),
                "factor_source": f.get('factor_source'),
                "notes": f.get('notes')
            })
            
        self._session.bulk_insert_mappings(ZoneGrowthFactor, mappings)
        self._session.flush()


class ForecastResultRepository(BaseRepository[ForecastResult]):
    """Repository for Forecast Results."""
    
    def __init__(self, session):
        super().__init__(ForecastResult, session)
        
    def get_by_scenario(self, scenario_id: int) -> Optional[ForecastResult]:
        """Get result for specific scenario."""
        return (
            self._session.query(ForecastResult)
            .filter(ForecastResult.scenario_id == scenario_id)
            .first()
        )
        

class ScenarioComparisonRepository(BaseRepository[ScenarioComparison]):
    """Repository for managing multi-scenario comparisons."""
    
    def __init__(self, session):
        super().__init__(ScenarioComparison, session)
        
    def get_by_project(self, project_id: int) -> List[ScenarioComparison]:
        return (
            self._session.query(ScenarioComparison)
            .filter(ScenarioComparison.project_id == project_id)
            .order_by(ScenarioComparison.created_at.desc())
            .all()
        )
        
    def get_alerts(self, comparison_id: int, min_level: str = None) -> List[ComparisonAlert]:
        """Get alerts, optionally filtered by min severity level."""
        query = self._session.query(ComparisonAlert).filter(
            ComparisonAlert.comparison_id == comparison_id
        )
        
        if min_level == "ERROR":
            query = query.filter(ComparisonAlert.alert_level == "ERROR")
        elif min_level == "WARNING":
            query = query.filter(ComparisonAlert.alert_level.in_(["ERROR", "WARNING"]))
            
        return query.order_by(ComparisonAlert.max_pct_change.desc()).all()
