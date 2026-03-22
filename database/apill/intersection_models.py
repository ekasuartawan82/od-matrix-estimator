"""
APILL Module - Intersection Geometry Models
Implements PRD Section 1.1: Digital Intersection Inventory
"""
from sqlalchemy import Column, String, Float, Boolean, DateTime, ForeignKey, Integer, Uuid
from sqlalchemy.orm import relationship
import uuid
from datetime import datetime

from od_matrix_app.database.base import Base  # Your existing base class

class Intersection(Base):
    """
    Represents a signalized intersection with complete inventory data.
    """
    __tablename__ = 'apill_intersections'
    
    # Primary identification
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id = Column(Integer, ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    name = Column(String(200), nullable=False, index=True)
    
    # Geographic location
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    
    # Survey metadata
    survey_date = Column(DateTime, nullable=True)
    surveyor_name = Column(String(100), nullable=True)
    
    # Environmental characteristics (PKJI 2023 parameters)
    area_type = Column(String(20), nullable=False)  # Affects adjustment factors
    city_size = Column(String(20), nullable=False)  # F_CS adjustment
    side_friction = Column(String(20), nullable=False)  # F_SF adjustment
    land_use = Column(String(100), nullable=True)
    
    # Pavement characteristics
    pavement_type = Column(String(20), nullable=True)
    pavement_condition = Column(String(20), nullable=True)
    
    # Audit fields
    created_at = Column(DateTime, default=datetime.now, nullable=False)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, nullable=False)
    
    # Relationships
    project = relationship("Project", back_populates="apill_intersections")
    approaches = relationship("Approach", back_populates="intersection", 
                             cascade="all, delete-orphan", 
                             order_by="Approach.direction")
    photos = relationship("IntersectionPhoto", back_populates="intersection",
                         cascade="all, delete-orphan")
    
    # Relationships for Traffic/Signal/Analysis
    volume_snapshots = relationship("od_matrix_app.database.apill.traffic_models.VolumeSnapshot", 
                                    back_populates="intersection", 
                                    cascade="all, delete-orphan")
    signal_phases = relationship("od_matrix_app.database.apill.signal_models.SignalPhase", 
                                 back_populates="intersection", 
                                 cascade="all, delete-orphan")
    analysis_results = relationship("od_matrix_app.database.apill.analysis_models.AnalysisResult", 
                                    back_populates="intersection", 
                                    cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Intersection(id={self.id}, name='{self.name}')>"
    
    @property
    def approach_count(self):
        """Returns number of approaches (3 for T-junction, 4 for 4-leg)"""
        return len(self.approaches)
    
    def get_approach(self, direction: str):
        """Get specific approach by direction (North, South, East, West)"""
        for approach in self.approaches:
            if approach.direction.upper() == direction.upper():
                return approach
        return None


class Approach(Base):
    """
    Represents one approach (kaki simpang) of an intersection.
    """
    __tablename__ = 'apill_approaches'
    
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    intersection_id = Column(Uuid(as_uuid=True), 
                            ForeignKey('apill_intersections.id', ondelete='CASCADE'), 
                            nullable=False, index=True)
    
    # Approach identification
    direction = Column(String(10), nullable=False)  # North, South, East, West
    type = Column(String(10), nullable=True)  # Major or Minor
    
    # Geometric dimensions (meters)
    width_total = Column(Float, nullable=False)  # Total width including median, shoulder
    width_effective = Column(Float, nullable=False)  # Effective width for saturation flow calculation
    
    # Median
    median = Column(Boolean, default=False)
    median_width = Column(Float, default=0.0)
    
    # Shoulders
    shoulder_left = Column(Float, default=0.0)
    shoulder_right = Column(Float, default=0.0)
    
    # Parking
    parking = Column(Boolean, default=False)
    parking_width = Column(Float, default=0.0)
    
    # Gradient (percentage, can be negative for downslope)
    gradient = Column(Float, default=0.0)
    
    # Pavement (can override intersection-level if different per approach)
    pavement_type = Column(String(20), nullable=True)
    pavement_condition = Column(String(20), nullable=True)
    
    # Relationships
    intersection = relationship("Intersection", back_populates="approaches")
    lanes = relationship("Lane", back_populates="approach", 
                        cascade="all, delete-orphan",
                        order_by="Lane.lane_number")
    
    def __repr__(self):
        return f"<Approach(direction='{self.direction}', width={self.width_effective}m)>"
    
    @property
    def lane_count(self):
        """Returns number of lanes in this approach"""
        return len(self.lanes)
    
    def calculate_effective_width(self):
        """
        Calculate effective width: Total - (median + parking + shoulders)
        Should be called after all geometric data is entered.
        """
        self.width_effective = (self.width_total or 0.0) - (
            (self.median_width or 0.0) if self.median else 0.0
        ) - (
            (self.parking_width or 0.0) if self.parking else 0.0
        ) - (self.shoulder_left or 0.0) - (self.shoulder_right or 0.0)
        
        return self.width_effective


class Lane(Base):
    """
    Represents individual lane within an approach.
    """
    __tablename__ = 'apill_lanes'
    
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    approach_id = Column(Uuid(as_uuid=True), 
                        ForeignKey('apill_approaches.id', ondelete='CASCADE'), 
                        nullable=False, index=True)
    
    lane_number = Column(Integer, nullable=False)  # 1, 2, 3... (left to right)
    lane_type = Column(String(20), nullable=False)  # Through, Right, Left, Shared
    width = Column(Float, nullable=False)  # meters (typically 2.5-4.0m)
    
    # Relationships
    approach = relationship("Approach", back_populates="lanes")
    
    def __repr__(self):
        return f"<Lane(number={self.lane_number}, type='{self.lane_type}', width={self.width}m)>"


class IntersectionPhoto(Base):
    """
    Photo documentation of intersection conditions.
    """
    __tablename__ = 'apill_intersection_photos'
    
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    intersection_id = Column(Uuid(as_uuid=True), 
                            ForeignKey('apill_intersections.id', ondelete='CASCADE'), 
                            nullable=False, index=True)
    
    approach_direction = Column(String(10), nullable=True)  # Which approach this photo documents
    photo_path = Column(String(500), nullable=False)  # Relative path
    description = Column(String(200), nullable=True)
    upload_timestamp = Column(DateTime, default=datetime.now, nullable=False)
    
    # Relationships
    intersection = relationship("Intersection", back_populates="photos")
    
    def __repr__(self):
        return f"<IntersectionPhoto(id={self.id}, path='{self.photo_path}')>"
