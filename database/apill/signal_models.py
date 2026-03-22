"""
APILL Module - Signal Phase Configuration Models
Implements PRD Section 1.3: Signal Phase Configuration
"""
from sqlalchemy import Column, String, Float, Integer, ForeignKey, UniqueConstraint, Uuid
from sqlalchemy.orm import relationship
import uuid

from od_matrix_app.database.base import Base

class SignalPhase(Base):
    """
    Represents one phase in a signal cycle.
    """
    __tablename__ = 'apill_signal_phases'
    
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    intersection_id = Column(Uuid(as_uuid=True), 
                            ForeignKey('apill_intersections.id', ondelete='CASCADE'), 
                            nullable=False, index=True)
    
    phase_number = Column(Integer, nullable=False)  # 1, 2, 3, 4
    
    # Timing (seconds)
    green_time = Column(Float, nullable=False)
    yellow_time = Column(Float, default=3.0)
    all_red_time = Column(Float, default=2.0)
    
    # Lost times (seconds)
    startup_lost_time = Column(Float, default=2.0)
    clearance_lost_time = Column(Float, default=1.0)
    
    # Relationships
    intersection = relationship("od_matrix_app.database.apill.intersection_models.Intersection", back_populates="signal_phases") # Updated to string ref
    phase_movements = relationship("PhaseMovement", back_populates="phase",
                                  cascade="all, delete-orphan")
    
    # Ensure phase numbers are unique within an intersection
    __table_args__ = (
        UniqueConstraint('intersection_id', 'phase_number', name='uq_intersection_phase'),
    )
    
    def __repr__(self):
        return f"<SignalPhase(phase={self.phase_number}, green={self.green_time}s)>"
    
    @property
    def effective_green(self):
        """Effective green time = green_time - startup_lost_time"""
        return self.green_time - self.startup_lost_time
    
    @property
    def total_time(self):
        """Total time for this phase = green + yellow + all_red"""
        return self.green_time + self.yellow_time + self.all_red_time


class PhaseMovement(Base):
    """
    Assignment of turning movements to signal phases.
    This is a many-to-many relationship represented explicitly.
    """
    __tablename__ = 'apill_phase_movements'
    
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    phase_id = Column(Uuid(as_uuid=True), 
                     ForeignKey('apill_signal_phases.id', ondelete='CASCADE'), 
                     nullable=False, index=True)
    
    approach_direction = Column(String(10), nullable=False)  # North, South, East, West
    movement_type = Column(String(10), nullable=False)  # Through, Right, Left, UTurn
    
    # Relationships
    phase = relationship("SignalPhase", back_populates="phase_movements")
    
    # Ensure a movement can only be assigned to one phase (no duplicates)
    __table_args__ = (
        UniqueConstraint('phase_id', 'approach_direction', 'movement_type', 
                        name='uq_phase_movement'),
    )
    
    def __repr__(self):
        return f"<PhaseMovement({self.approach_direction}-{self.movement_type} in Phase)>"
