"""
APILL Module - Intersection Repository
Provides CRUD operations for intersection inventory data.
"""
from typing import List, Optional
from sqlalchemy.orm import Session, joinedload
from uuid import UUID

from od_matrix_app.database.apill.intersection_models import (
    Intersection, Approach, Lane, IntersectionPhoto
)
from od_matrix_app.database.apill.traffic_models import VolumeSnapshot, TurningMovement
from od_matrix_app.database.apill.signal_models import SignalPhase, PhaseMovement

class IntersectionRepository:
    """Repository for intersection data access"""
    
    def __init__(self, session: Session):
        self.session = session
    
    # ===== CREATE Operations =====
    
    def create_intersection(self, intersection: Intersection) -> Intersection:
        """Create new intersection with all related data"""
        self.session.add(intersection)
        self.session.commit()
        self.session.refresh(intersection)
        return intersection
    
    def add_approach(self, intersection_id: UUID, approach: Approach) -> Approach:
        """Add approach to existing intersection"""
        approach.intersection_id = intersection_id
        approach.calculate_effective_width()  # Ensure effective width computed
        self.session.add(approach)
        self.session.commit()
        self.session.refresh(approach)
        return approach
    
    def add_lane(self, approach_id: UUID, lane: Lane) -> Lane:
        """Add lane to existing approach"""
        lane.approach_id = approach_id
        self.session.add(lane)
        self.session.commit()
        self.session.refresh(lane)
        return lane
    
    # ===== READ Operations =====
    
    def get_intersection_by_id(self, intersection_id: UUID, 
                               load_relationships: bool = False) -> Optional[Intersection]:
        """Get intersection by ID, optionally load all relationships"""
        query = self.session.query(Intersection).filter_by(id=intersection_id)
        
        if load_relationships:
            query = query.options(
                joinedload(Intersection.approaches).joinedload(Approach.lanes),
                joinedload(Intersection.photos),
                joinedload(Intersection.volume_snapshots),
                joinedload(Intersection.signal_phases)
            )
        
        return query.first()
    
    def get_intersections_by_project(self, project_id: int) -> List[Intersection]:
        """Get all intersections for a project"""
        return self.session.query(Intersection).filter_by(
            project_id=project_id
        ).order_by(Intersection.name).all()
    
    def get_approach_by_direction(self, intersection_id: UUID, 
                                   direction: str) -> Optional[Approach]:
        """Get specific approach by direction"""
        return self.session.query(Approach).filter_by(
            intersection_id=intersection_id,
            direction=direction
        ).first()
    
    # ===== UPDATE Operations =====
    
    def update_intersection(self, intersection_id: UUID, **kwargs) -> Intersection:
        """Update intersection properties"""
        intersection = self.get_intersection_by_id(intersection_id)
        if not intersection:
            raise ValueError(f"Intersection {intersection_id} not found")
        
        for key, value in kwargs.items():
            if hasattr(intersection, key):
                setattr(intersection, key, value)
        
        self.session.commit()
        self.session.refresh(intersection)
        return intersection
    
    def update_approach(self, approach_id: UUID, **kwargs) -> Approach:
        """Update approach properties and recalculate effective width"""
        approach = self.session.query(Approach).filter_by(id=approach_id).first()
        if not approach:
            raise ValueError(f"Approach {approach_id} not found")
        
        for key, value in kwargs.items():
            if hasattr(approach, key):
                setattr(approach, key, value)
        
        # Recalculate effective width after any geometric change
        if any(k in kwargs for k in ['width_total', 'median_width', 'parking_width', 
                                      'shoulder_left', 'shoulder_right']):
            approach.calculate_effective_width()
        
        self.session.commit()
        self.session.refresh(approach)
        return approach
    
    # ===== DELETE Operations =====
    
    def delete_intersection(self, intersection_id: UUID) -> bool:
        """Delete intersection (cascades to all children)"""
        intersection = self.get_intersection_by_id(intersection_id)
        if not intersection:
            return False
        
        self.session.delete(intersection)
        self.session.commit()
        return True
    
    def delete_approach(self, approach_id: UUID) -> bool:
        """Delete approach (cascades to lanes)"""
        approach = self.session.query(Approach).filter_by(id=approach_id).first()
        if not approach:
            return False
        
        self.session.delete(approach)
        self.session.commit()
        return True
