"""
APILL Module - Traffic Volume Models
Implements PRD Section 1.2: Traffic Volume Integration
"""
from sqlalchemy import Column, String, Float, Integer, DateTime, ForeignKey, Enum as SQLEnum, Uuid
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime
from enum import Enum

from od_matrix_app.database.base import Base

# Enumerations for type safety
class PeriodType(str, Enum):
    AM_PEAK = "AM_Peak"
    PM_PEAK = "PM_Peak"
    MIDDAY = "Midday"
    WEEKEND = "Weekend"
    CUSTOM = "Custom"

class VolumeSource(str, Enum):
    OD_ASSIGNMENT = "OD_Assignment"
    MANUAL_COUNT = "Manual_Count"
    EXTERNAL_IMPORT = "External_Import"

class MovementType(str, Enum):
    THROUGH = "Through"
    RIGHT = "Right"
    LEFT = "Left"
    UTURN = "UTurn"


class VolumeSnapshot(Base):
    """
    Represents traffic volume data for an intersection at a specific time period.
    One intersection can have multiple snapshots.
    """
    __tablename__ = 'apill_volume_snapshots'
    
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    intersection_id = Column(Uuid(as_uuid=True), 
                            ForeignKey('apill_intersections.id', ondelete='CASCADE'), 
                            nullable=False, index=True)
    
    # Time period identification
    period = Column(SQLEnum(PeriodType), nullable=False)
    survey_date = Column(DateTime, nullable=False)
    duration_minutes = Column(Integer, default=60)  # Survey duration (typically 60 min)
    
    # Data source
    source = Column(SQLEnum(VolumeSource), nullable=False)
    od_assignment_id = Column(Integer, nullable=True)  # FK to ODMatrix if needed (currently Integer in existing)
    
    # Metadata
    created_at = Column(DateTime, default=datetime.now, nullable=False)
    
    # Relationships
    intersection = relationship("od_matrix_app.database.apill.intersection_models.Intersection", back_populates="volume_snapshots")
    turning_movements = relationship("TurningMovement", back_populates="snapshot",
                                    cascade="all, delete-orphan")
    analysis_results = relationship("od_matrix_app.database.apill.analysis_models.AnalysisResult", 
                                    back_populates="volume_snapshot", 
                                    cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<VolumeSnapshot(period='{self.period}', date={self.survey_date})>"
    
    def get_total_volume_pce(self):
        """Calculate total PCE volume for all movements"""
        return sum(tm.pce_volume for tm in self.turning_movements)


class TurningMovement(Base):
    """
    Represents traffic volume for a specific turning movement.
    """
    __tablename__ = 'apill_turning_movements'
    
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    snapshot_id = Column(Uuid(as_uuid=True), 
                        ForeignKey('apill_volume_snapshots.id', ondelete='CASCADE'), 
                        nullable=False, index=True)
    
    # Movement identification
    approach_direction = Column(String(10), nullable=False)  # North, South, East, West
    movement_type = Column(SQLEnum(MovementType), nullable=False)  # Through, Right, Left, UTurn
    
    # Volume by vehicle type (vehicles per hour)
    volume_lv = Column(Integer, nullable=False, default=0)
    volume_hv = Column(Integer, nullable=False, default=0)
    volume_mc = Column(Integer, nullable=False, default=0)
    
    # EMP factors (Equivalent Motorcycle Point) - PKJI 2023 values
    emp_lv = Column(Float, default=1.0)
    emp_hv = Column(Float, nullable=False)
    emp_mc = Column(Float, nullable=False)
    
    # Computed PCE volume
    pce_volume = Column(Float, nullable=False)
    
    # Relationships
    snapshot = relationship("VolumeSnapshot", back_populates="turning_movements")
    
    def __repr__(self):
        return f"<TurningMovement({self.approach_direction}-{self.movement_type}: {self.pce_volume} pce/hr)>"
    
    def calculate_pce_volume(self):
        """Calculate PCE volume from vehicle counts and EMP factors"""
        self.pce_volume = (
            self.volume_lv * self.emp_lv +
            self.volume_hv * self.emp_hv +
            self.volume_mc * self.emp_mc
        )
        return self.pce_volume
