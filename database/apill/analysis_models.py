"""
APILL Module - Analysis Results and State Management
Implements PRD Section 1.4 (Calculation Results) and 1.5 (State Management)
"""
from sqlalchemy import Column, String, Float, DateTime, ForeignKey, Enum as SQLEnum, Text, Uuid
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime
from enum import Enum

from od_matrix_app.database.base import Base

# CRITICAL: State Management Enum
class CalculationStatus(str, Enum):
    """
    State machine for calculation results validity.
    """
    DRAFT = "DRAFT"
    VALID = "VALID"
    STALE = "STALE"
    LOCKED = "LOCKED"


class AnalysisResult(Base):
    """
    Stores intersection performance analysis results.
    """
    __tablename__ = 'apill_analysis_results'
    
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    intersection_id = Column(Uuid(as_uuid=True), 
                            ForeignKey('apill_intersections.id', ondelete='CASCADE'), 
                            nullable=False, index=True)
    volume_snapshot_id = Column(Uuid(as_uuid=True), 
                               ForeignKey('apill_volume_snapshots.id', ondelete='CASCADE'), 
                               nullable=False, index=True)
    
    # Cycle time used for this analysis
    cycle_time = Column(Float, nullable=False)  # seconds
    
    # Intersection-wide performance metrics
    average_delay = Column(Float, nullable=True)  # seconds per vehicle
    intersection_los = Column(String(1), nullable=True)  # A, B, C, D, E, F
    
    # State management (CRITICAL FEATURE)
    calculation_status = Column(SQLEnum(CalculationStatus), 
                               default=CalculationStatus.DRAFT, 
                               nullable=False)
    
    # Timestamps
    calculated_at = Column(DateTime, nullable=True)  # When calculation performed
    exported_at = Column(DateTime, nullable=True)  # When exported to report (triggers LOCKED)
    
    # Relationships
    intersection = relationship("od_matrix_app.database.apill.intersection_models.Intersection", back_populates="analysis_results")
    volume_snapshot = relationship("od_matrix_app.database.apill.traffic_models.VolumeSnapshot", back_populates="analysis_results")
    approach_results = relationship("ApproachResult", back_populates="analysis_result",
                                   cascade="all, delete-orphan")
    dependencies = relationship("CalculationDependency", back_populates="analysis_result",
                               cascade="all, delete-orphan")
    # optimization_runs placeholder
    
    def __repr__(self):
        return f"<AnalysisResult(status={self.calculation_status}, avg_delay={self.average_delay})>"


class ApproachResult(Base):
    """
    Performance metrics for individual approach.
    """
    __tablename__ = 'apill_approach_results'
    
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_result_id = Column(Uuid(as_uuid=True), 
                               ForeignKey('apill_analysis_results.id', ondelete='CASCADE'), 
                               nullable=False, index=True)
    
    approach_direction = Column(String(10), nullable=False)  # North, South, East, West
    
    # Demand
    demand_pce = Column(Float, nullable=False)  # pcu/hour
    
    # Capacity calculation components
    saturation_flow_base = Column(Float, nullable=False)
    saturation_flow_adjusted = Column(Float, nullable=False)
    capacity = Column(Float, nullable=False)
    
    # Performance metrics
    degree_saturation = Column(Float, nullable=False)
    delay = Column(Float, nullable=False)
    queue_avg = Column(Float, nullable=False)
    queue_95 = Column(Float, nullable=False)
    los = Column(String(1), nullable=False)
    
    # Relationships
    analysis_result = relationship("AnalysisResult", back_populates="approach_results")
    
    def __repr__(self):
        return f"<ApproachResult({self.approach_direction}: DS={self.degree_saturation:.2f}, LOS={self.los})>"


class CalculationDependency(Base):
    """
    Tracks data dependencies for state management.
    """
    __tablename__ = 'apill_calculation_dependencies'
    
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_result_id = Column(Uuid(as_uuid=True), 
                               ForeignKey('apill_analysis_results.id', ondelete='CASCADE'), 
                               nullable=False, index=True)
    
    dependency_type = Column(String(30), nullable=False)  # 'GEOMETRY', 'VOLUME', 'PHASE'
    dependency_id = Column(Uuid(as_uuid=True), nullable=False)  # ID of dependent entity
    dependency_checksum = Column(String(64), nullable=True)  # MD5/SHA256
    
    # Relationships
    analysis_result = relationship("AnalysisResult", back_populates="dependencies")
    
    def __repr__(self):
        return f"<CalculationDependency(type={self.dependency_type}, id={self.dependency_id})>"
