
import logging
from typing import List, Dict, Optional
from od_matrix_app.repositories.base import BaseRepository
from od_matrix_app.database.models import ZoneGrowthFactor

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
