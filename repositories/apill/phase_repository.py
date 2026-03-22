"""
APILL Module - Phase Repository
Manages signal phase configurations.
"""
from typing import List, Optional
from sqlalchemy.orm import Session, joinedload
from uuid import UUID

from od_matrix_app.database.apill.signal_models import SignalPhase, PhaseMovement


class PhaseRepository:
    """Repository for signal phases"""
    
    def __init__(self, session: Session):
        self.session = session
    
    def create_phase(self, phase: SignalPhase) -> SignalPhase:
        """Create signal phase"""
        self.session.add(phase)
        self.session.commit()
        self.session.refresh(phase)
        return phase
    
    def add_phase_movement(self, phase_id: UUID, movement: PhaseMovement) -> PhaseMovement:
        """Add movement to phase"""
        movement.phase_id = phase_id
        self.session.add(movement)
        self.session.commit()
        self.session.refresh(movement)
        return movement
    
    def get_phase_by_id(self, phase_id: UUID, load_movements: bool = False) -> Optional[SignalPhase]:
        """Get phase by ID"""
        query = self.session.query(SignalPhase).filter_by(id=phase_id)
        
        if load_movements:
            query = query.options(joinedload(SignalPhase.phase_movements))
        
        return query.first()
    
    def get_phases_for_intersection(self, intersection_id: UUID, 
                                     load_movements: bool = False) -> List[SignalPhase]:
        """Get all phases for an intersection"""
        query = self.session.query(SignalPhase).filter_by(intersection_id=intersection_id)
        
        if load_movements:
            query = query.options(joinedload(SignalPhase.phase_movements))
        
        return query.order_by(SignalPhase.phase_number).all()
    
    def get_cycle_time(self, intersection_id: UUID) -> float:
        """Calculate total cycle time for intersection"""
        phases = self.get_phases_for_intersection(intersection_id)
        return sum(p.total_time for p in phases)
    
    def update_phase(self, phase_id: UUID, **kwargs) -> SignalPhase:
        """Update phase timing"""
        phase = self.get_phase_by_id(phase_id)
        if not phase:
            raise ValueError(f"Phase {phase_id} not found")
        
        for key, value in kwargs.items():
            if hasattr(phase, key):
                setattr(phase, key, value)
        
        self.session.commit()
        self.session.refresh(phase)
        return phase
    
    def delete_phase(self, phase_id: UUID) -> bool:
        """Delete phase (cascades to phase movements)"""
        phase = self.get_phase_by_id(phase_id)
        if not phase:
            return False
        
        self.session.delete(phase)
        self.session.commit()
        return True
