"""
APILL Module - Volume Repository
Manages traffic volume snapshots and turning movements.
"""
from typing import List, Optional
from sqlalchemy.orm import Session, joinedload
from uuid import UUID

from od_matrix_app.database.apill.traffic_models import VolumeSnapshot, TurningMovement


class VolumeRepository:
    """Repository for traffic volumes"""
    
    def __init__(self, session: Session):
        self.session = session
    
    def create_snapshot(self, snapshot: VolumeSnapshot) -> VolumeSnapshot:
        """Create volume snapshot with turning movements"""
        self.session.add(snapshot)
        self.session.commit()
        self.session.refresh(snapshot)
        return snapshot
    
    def add_turning_movement(self, snapshot_id: UUID, movement: TurningMovement) -> TurningMovement:
        """Add turning movement to snapshot"""
        movement.snapshot_id = snapshot_id
        movement.calculate_pce_volume()  # Ensure PCE computed
        self.session.add(movement)
        self.session.commit()
        self.session.refresh(movement)
        return movement
    
    def get_snapshot_by_id(self, snapshot_id: UUID, load_movements: bool = False) -> Optional[VolumeSnapshot]:
        """Get snapshot by ID"""
        query = self.session.query(VolumeSnapshot).filter_by(id=snapshot_id)
        
        if load_movements:
            query = query.options(joinedload(VolumeSnapshot.turning_movements))
        
        return query.first()
    
    def get_snapshots_for_intersection(self, intersection_id: UUID) -> List[VolumeSnapshot]:
        """Get all volume snapshots for an intersection"""
        return self.session.query(VolumeSnapshot).filter_by(
            intersection_id=intersection_id
        ).order_by(VolumeSnapshot.survey_date.desc()).all()
    
    def update_movement(self, movement_id: UUID, **kwargs) -> TurningMovement:
        """Update turning movement and recalculate PCE"""
        movement = self.session.query(TurningMovement).filter_by(id=movement_id).first()
        if not movement:
            raise ValueError(f"Movement {movement_id} not found")
        
        for key, value in kwargs.items():
            if hasattr(movement, key):
                setattr(movement, key, value)
        
        # Recalculate PCE if volume or EMP changed
        if any(k in kwargs for k in ['volume_lv', 'volume_hv', 'volume_mc', 
                                      'emp_lv', 'emp_hv', 'emp_mc']):
            movement.calculate_pce_volume()
        
        self.session.commit()
        self.session.refresh(movement)
        return movement
    
    def delete_snapshot(self, snapshot_id: UUID) -> bool:
        """Delete snapshot (cascades to turning movements)"""
        snapshot = self.get_snapshot_by_id(snapshot_id)
        if not snapshot:
            return False
        
        self.session.delete(snapshot)
        self.session.commit()
        return True
