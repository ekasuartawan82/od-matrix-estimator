"""
database/models.py
SQLAlchemy ORM Models.
"""

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    ForeignKey,
    DateTime,
    Boolean,
    Text,
    JSON,
    Index,
)
from sqlalchemy.orm import relationship, validates
from sqlalchemy.sql import func
import sqlalchemy
from .base import Base
import numpy as np
import json

# Import APILL models to register them with Base.metadata
from od_matrix_app.database.apill.intersection_models import Intersection, Approach, Lane, IntersectionPhoto
from od_matrix_app.database.apill.traffic_models import VolumeSnapshot, TurningMovement
from od_matrix_app.database.apill.signal_models import SignalPhase, PhaseMovement
from od_matrix_app.database.apill.analysis_models import AnalysisResult, ApproachResult, CalculationDependency


class Project(Base):
    __tablename__ = "projects"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    location = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    status = Column(String(50), default="draft", index=True)

    # Missing fields from PRD
    analysis_year = Column(Integer, nullable=True)
    project_type = Column(
        String(50), nullable=True
    )  # e.g. 'new_infra', 'traffic_impact'
    quality_tier = Column(Integer, default=4)  # Cached aggregate tier

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Validation / Audit Metadata
    meta_info = Column(JSON, nullable=True) # e.g. {"restored": true, "audit_log": []}

    # Relationships
    # CASCADE deletions enforced at ORM level and Database level
    zones = relationship(
        "Zone",
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    nodes = relationship(
        "NetworkNode",
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    links = relationship(
        "NetworkLink",
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    od_matrices = relationship(
        "ODMatrix",
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    cost_matrices = relationship(
        "CostMatrix",
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    traffic_counts = relationship(
        "TrafficCount",
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    calibration_histories = relationship(
        "CalibrationHistory",
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    forecast_scenarios = relationship(
        "ForecastScenario",
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    # APILL Relationship
    apill_intersections = relationship(
        "od_matrix_app.database.apill.intersection_models.Intersection",
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self):
        return f"<Project(id={self.id}, name='{self.name}')>"

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "location": self.location,
            "description": self.description,
            "status": self.status,
            "analysis_year": self.analysis_year,
            "quality_tier": self.quality_tier,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Zone(Base):
    __tablename__ = "zones"

    id = Column(Integer, primary_key=True, index=True)
    # Fix: ON DELETE CASCADE
    project_id = Column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    zone_id = Column(Integer, nullable=False)  # User defined ID
    name = Column(String(255), nullable=True)
    production = Column(Float, default=0.0)
    attraction = Column(Float, default=0.0)
    # is_external removed, use zone_type

    # Missing PRD fields
    centroid_x = Column(Float, nullable=True)
    centroid_y = Column(Float, nullable=True)
    zone_type = Column(String(50), default="internal")  # internal, external, generator
    
    # Invariant Enforcement: Explicit Link to Centroid Node
    centroid_node_id = Column(
        Integer,
        ForeignKey("network_nodes.id", ondelete="SET NULL"),
        nullable=True,
        unique=True
    )

    @property
    def is_external(self) -> bool:
        return self.zone_type == "external"

    # Relationships
    project = relationship("Project", back_populates="zones")
    # Updated relationship to use FK
    centroid_node = relationship(
        "NetworkNode", 
        foreign_keys=[centroid_node_id], 
        back_populates="zone"
    )

    def __repr__(self):
        return f"<Zone(id={self.id}, zone_id={self.zone_id}, type='{self.zone_type}')>"


class NetworkNode(Base):
    __tablename__ = "network_nodes"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    node_id = Column(Integer, nullable=False)
    name = Column(String(255), nullable=True)
    x = Column(Float, nullable=True)
    y = Column(Float, nullable=True)
    is_centroid = Column(Boolean, default=False)

    # Legacy Reference (Deprecated in favor of Zone.centroid_node_id)
    zone_id_ref = Column(
        Integer,
        ForeignKey("zones.id", ondelete="SET NULL"),
        nullable=True,
        unique=True,
        index=True,
    )

    # Relationships
    project = relationship("Project", back_populates="nodes")
    
    # Explicit mapping to Zone via Zone.centroid_node_id
    zone = relationship(
        "Zone", 
        foreign_keys="[Zone.centroid_node_id]",
        back_populates="centroid_node"
    )

    outgoing_links = relationship(
        "NetworkLink",
        foreign_keys="[NetworkLink.source_node_id]",
        back_populates="source_node",
    )
    incoming_links = relationship(
        "NetworkLink",
        foreign_keys="[NetworkLink.target_node_id]",
        back_populates="target_node",
    )

    def __repr__(self):
        return f"<Node(id={self.id}, node_id={self.node_id})>"


class NetworkLink(Base):
    __tablename__ = "network_links"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Updated Schema for Invariants
    link_id = Column(Integer, nullable=True)
    name = Column(String(255), nullable=True)
    link_type = Column(String(50), default='road', nullable=False) # 'road' or 'connector'

    # Explicit Indexes
    source_node_id = Column(
        Integer,
        ForeignKey("network_nodes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_node_id = Column(
        Integer,
        ForeignKey("network_nodes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    length = Column(Float, default=0.0)  # km
    capacity = Column(Float, default=0.0)  # pcu/h
    free_flow_speed = Column(Float, default=0.0)  # km/h
    lanes = Column(Integer, default=1)  # PRD requirement

    # Relationships
    project = relationship("Project", back_populates="links")
    source_node = relationship(
        "NetworkNode", foreign_keys=[source_node_id], back_populates="outgoing_links"
    )
    target_node = relationship(
        "NetworkNode", foreign_keys=[target_node_id], back_populates="incoming_links"
    )

    @property
    def is_connector(self) -> bool:
        return self.link_type == 'connector'

    @property
    def from_node(self) -> int:
        """User-facing Source Node ID."""
        return self.source_node.node_id if self.source_node else 0

    @property
    def to_node(self) -> int:
        """User-facing Target Node ID."""
        return self.target_node.node_id if self.target_node else 0
        
    @property
    def speed_kmh(self) -> float:
        """Alias for free_flow_speed."""
        return self.free_flow_speed
        
    @property
    def road_type(self) -> str:
        """Placeholder for road type (not yet in schema)."""
        return "Link"

    def __repr__(self):
        return f"<Link(id={self.id}, {self.source_node_id}->{self.target_node_id})>"


class TrafficCount(Base):
    __tablename__ = "traffic_counts"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    link_id = Column(
        Integer,
        ForeignKey("network_links.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    name = Column(String(255), nullable=True)
    volume = Column(Float, nullable=False)
    count_date = Column(DateTime, nullable=True)
    count_type = Column(String(50), nullable=True)
    direction = Column(String(20), default='bidirectional') # inbound, outbound, bidirectional
    reliability = Column(String(20), default='high') # high, medium, low

    # Relationships
    project = relationship("Project", back_populates="traffic_counts")
    link = relationship("NetworkLink", backref="traffic_counts")


class CostMatrix(Base):
    __tablename__ = "cost_matrices"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    matrix_type = Column(String(50), nullable=False)
    is_derived = Column(Boolean, default=False)
    matrix_data = Column(JSON, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    project = relationship("Project", back_populates="cost_matrices")

    def get_matrix_as_numpy(self) -> np.ndarray:
        if not self.matrix_data:
            return np.array([])
            
        data = self.matrix_data
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except json.JSONDecodeError:
                return np.array([])
        return np.array(data)

    def set_matrix_from_numpy(self, matrix: np.ndarray):
        self.matrix_data = matrix.tolist()


class ODMatrix(Base):
    __tablename__ = "od_matrices"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    matrix_type = Column(String(50), nullable=False)
    method_used = Column(String(50), nullable=True)
    parameters = Column(JSON, nullable=True)

    total_trips = Column(Float, default=0.0)
    matrix_data = Column(JSON, nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("ix_od_matrices_project_type", "project_id", "matrix_type"),
        Index("ix_od_matrices_created", "created_at"),
    )

    # Relationships
    project = relationship("Project", back_populates="od_matrices")

    # Relationship to validation result
    validation_result = relationship(
        "ValidationResult",
        back_populates="od_matrix",
        uselist=False,
        cascade="all, delete-orphan",
    )

    # REVISED: Ancestry Tracking (User Request)
    parent_matrix_id = Column(Integer, ForeignKey("od_matrices.id"), nullable=True)
    children = relationship("ODMatrix", 
        backref=sqlalchemy.orm.backref('parent', remote_side=[id])
    )

    def get_matrix_as_numpy(self) -> np.ndarray:
        if not self.matrix_data:
            return np.array([])
        
        data = self.matrix_data
        # If SQLAlchemy already deserialized it to a list, use it directly.
        # If it's a string (e.g. legacy/SQLite raw storage), parse it.
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except json.JSONDecodeError:
                return np.array([])
                
        return np.array(data)

    def set_matrix_from_numpy(self, matrix: np.ndarray):
        # Store as list. SQLAlchemy JSON type handles serialization.
        # Ideally we don't dump to string unless we are 100% sure we want double-encoding.
        # Given the error, it seems we want a list.
        self.matrix_data = matrix.tolist()
        self.total_trips = float(np.nansum(matrix))


class ValidationResult(Base):
    __tablename__ = "validation_results"

    id = Column(Integer, primary_key=True, index=True)
    od_matrix_id = Column(
        Integer,
        ForeignKey("od_matrices.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    # Overall metrics
    rmse = Column(Float, nullable=False)
    r_squared = Column(Float, nullable=False)
    geh_pass_percentage = Column(Float, nullable=False)

    # Additional metrics
    geh_avg = Column(Float)  # Average GEH across all links
    geh_max = Column(Float)  # Maximum GEH value
    percent_rmse = Column(Float)  # RMSE as % of mean observed

    # Link-level results
    link_results = Column(JSON)  # Array of per-link comparison

    # Quality assessment
    quality_tier = Column(Integer, nullable=False)

    # Timestamps
    validation_timestamp = Column(DateTime, default=func.now())

    # Relationship
    od_matrix = relationship("ODMatrix", back_populates="validation_result")

    def __repr__(self):
        return (
            f"<ValidationResult(id={self.id}, od_matrix_id={self.od_matrix_id}, "
            f"tier={self.quality_tier}, geh_pass={self.geh_pass_percentage:.1f}%)>"
        )

    @property
    def tier_description(self) -> str:
        """Return human-readable quality tier description."""
        descriptions = {
            1: "Excellent - Professional Grade",
            2: "Good - Acceptable for Submission",
            3: "Acceptable - Use with Caution",
            4: "Poor - Not Recommended",
        }
        return descriptions.get(self.quality_tier, "Unknown")

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "od_matrix_id": self.od_matrix_id,
            "rmse": self.rmse,
            "r_squared": self.r_squared,
            "geh_pass_percentage": self.geh_pass_percentage,
            "geh_avg": self.geh_avg,
            "geh_max": self.geh_max,
            "percent_rmse": self.percent_rmse,
            "quality_tier": self.quality_tier,
            "tier_description": self.tier_description,
            "link_count": len(self.link_results) if self.link_results else 0,
            "validation_timestamp": (
                self.validation_timestamp.isoformat()
                if self.validation_timestamp
                else None
            ),
        }


class CalibrationHistory(Base):
    __tablename__ = "calibration_history"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(
        Integer,
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Calibration metadata
    impedance_function = Column(
        String(50), nullable=False
    )  # 'exponential', 'power', 'tanner'
    cost_measure = Column(
        String(50), nullable=False
    )  # 'time', 'distance', 'generalized'

    # Complete calibration curve (JSON array)
    tested_values = Column(JSON, nullable=False)
    # Format: [
    #   {'parameter': 0.01, 'rmse': 892.3, 'r2': 0.72, 'geh_pass': 58.0},
    #   {'parameter': 0.02, 'rmse': 756.1, 'r2': 0.79, 'geh_pass': 65.0},
    #   ...
    # ]

    # Optimal parameter selected
    optimal_parameter = Column(Float, nullable=False)
    optimal_rmse = Column(Float, nullable=False)
    optimal_r2 = Column(Float, nullable=False)
    optimal_geh_pass = Column(Float, nullable=False)

    # Link to OD matrix generated with optimal parameter (optional)
    selected_od_matrix_id = Column(
        Integer,
        ForeignKey("od_matrices.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Timestamp
    calibration_timestamp = Column(DateTime, server_default=func.now())

    # Relationships
    project = relationship("Project", back_populates="calibration_histories")
    selected_od_matrix = relationship("ODMatrix", backref="calibration_history")

    def __repr__(self):
        return (
            f"<CalibrationHistory(id={self.id}, "
            f"function={self.impedance_function}, "
            f"optimal_param={self.optimal_parameter:.3f})>"
        )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "impedance_function": self.impedance_function,
            "cost_measure": self.cost_measure,
            "optimal_parameter": self.optimal_parameter,
            "optimal_rmse": self.optimal_rmse,
            "optimal_r2": self.optimal_r2,
            "optimal_geh_pass": self.optimal_geh_pass,
            "tested_count": len(self.tested_values) if self.tested_values else 0,
            "calibration_timestamp": (
                self.calibration_timestamp.isoformat()
                if self.calibration_timestamp
                else None
            ),
        }


# ==========================================
# FORECASTING MODULE MODELS (v1.1)
# ==========================================

from sqlalchemy import DDL, event, CheckConstraint
from sqlalchemy.schema import UniqueConstraint

class ForecastScenario(Base):
    __tablename__ = "forecast_scenarios"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)

    # Method configuration
    forecast_method = Column(String(20), nullable=False)  # 'furness' | 'dcgr'
    base_year = Column(Integer, nullable=False)
    target_year = Column(Integer, nullable=False)

    # REVISED v1.0.1: Single source of truth for beta
    beta_value = Column(Float, nullable=True)
    beta_source = Column(String(20), nullable=True)  # 'manual' | 'calibrated' | 'default'

    # Relationships
    base_matrix_id = Column(Integer, ForeignKey("od_matrices.id"), nullable=True)
    impedance_matrix_id = Column(Integer, ForeignKey("cost_matrices.id"), nullable=True)

    # REVISED v1.0.1: Diagnostics ONLY (read-only logs)
    config = Column(JSON, nullable=True)  # {iteration_logs, convergence_history, warnings}

    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    status = Column(String(20), default="draft")

    # Relationships
    project = relationship("Project", back_populates="forecast_scenarios")
    base_matrix = relationship("ODMatrix", foreign_keys=[base_matrix_id])
    impedance_matrix = relationship("CostMatrix", foreign_keys=[impedance_matrix_id])
    growth_factors = relationship("ZoneGrowthFactor", back_populates="scenario", cascade="all, delete-orphan")
    result = relationship("ForecastResult", back_populates="scenario", uselist=False, cascade="all, delete-orphan")

    def set_beta(self, value: float, source: str = "manual"):
        """
        Set beta value with validation.
        
        Args:
            value: Beta parameter (0.001 - 1.0 for exponential impedance)
            source: Origin of beta ('manual' | 'calibrated' | 'default')
        
        Raises:
            TypeError: If value is not numeric
            ValueError: If value outside valid range or invalid source
        """
        # Type validation
        if not isinstance(value, (int, float)):
            raise TypeError(f"Beta must be numeric, got {type(value).__name__}")
        
        # Range validation (general exponential bounds)
        if not (0.001 <= value <= 1.0):
            raise ValueError(f"Beta must be in [0.001, 1.0], got {value:.4f}")
        
        # Source enum validation
        valid_sources = {"manual", "calibrated", "default"}
        if source not in valid_sources:
            raise ValueError(
                f"Beta source must be one of {valid_sources}, got '{source}'"
            )
        
        self.beta_value = float(value)
        self.beta_source = source

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "method": self.forecast_method,
            "years": f"{self.base_year}->{self.target_year}",
            "beta": self.beta_value,
            "status": self.status
        }

# Trigger to enforce data integrity (prevent JSON modification of beta)
# FIXED: Removed WHEN clause to cover NULL/Empty attacks
trigger_ddl = DDL("""
CREATE TRIGGER IF NOT EXISTS prevent_beta_json_update
BEFORE UPDATE ON forecast_scenarios
FOR EACH ROW
BEGIN
    SELECT RAISE(FAIL, 'Beta updates must use ForecastScenario.set_beta() method')
    WHERE json_extract(NEW.config, '$.beta_value') IS NOT NULL;
END;
""")
event.listen(ForecastScenario.__table__, 'after_create', trigger_ddl)


class ZoneGrowthFactor(Base):
    __tablename__ = "zone_growth_factors"

    id = Column(Integer, primary_key=True, index=True)
    scenario_id = Column(Integer, ForeignKey("forecast_scenarios.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id = Column(Integer, ForeignKey("zones.id"), nullable=False)

    production_factor = Column(Float, nullable=False, default=1.0)
    attraction_factor = Column(Float, nullable=False, default=1.0)

    # Metadata for audit trail
    factor_source = Column(String(50), nullable=True)
    notes = Column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint('scenario_id', 'zone_id', name='uix_scenario_zone'),
        CheckConstraint(
            'production_factor >= 0.1 AND production_factor <= 10.0',
            name='ck_production_range'
        ),
        CheckConstraint(
            'attraction_factor >= 0.1 AND attraction_factor <= 10.0', 
            name='ck_attraction_range'
        ),
    )

    scenario = relationship("ForecastScenario", back_populates="growth_factors")
    zone = relationship("Zone")


class ForecastResult(Base):
    __tablename__ = "forecast_results"

    id = Column(Integer, primary_key=True, index=True)
    scenario_id = Column(Integer, ForeignKey("forecast_scenarios.id", ondelete="CASCADE"), nullable=False, unique=True)
    
    # Result matrix
    forecasted_matrix_id = Column(Integer, ForeignKey("od_matrices.id", ondelete="CASCADE"), nullable=False)

    # Performance metrics
    convergence_iterations = Column(Integer)
    # NEW: Convergence tracking
    convergence_status = Column(
        String(20), 
        nullable=False,
        default='unknown'
    )  # 'converged' | 'max_iterations' | 'failed'
    
    zero_cells_seeded = Column(
        Integer, 
        default=0
    )  # Count of OD cells that needed proportional seeding
    
    # NEW: Final convergence error
    final_convergence_error = Column(Float)  # Max row/col error at termination

    computation_time_seconds = Column(Float)
    max_row_error = Column(Float)
    max_col_error = Column(Float)

    # Validation against base year
    total_trips_base = Column(Float)
    total_trips_forecast = Column(Float)
    network_growth_rate = Column(Float)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    scenario = relationship("ForecastScenario", back_populates="result")
    forecasted_matrix = relationship("ODMatrix")


class ScenarioComparison(Base):
    __tablename__ = "scenario_comparisons"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(200), nullable=False)

    # Mandatory: 3 scenarios for comparison
    scenario_1_id = Column(Integer, ForeignKey("forecast_scenarios.id", ondelete="CASCADE"), nullable=False)
    scenario_2_id = Column(Integer, ForeignKey("forecast_scenarios.id", ondelete="CASCADE"), nullable=False)
    scenario_3_id = Column(Integer, ForeignKey("forecast_scenarios.id", ondelete="CASCADE"), nullable=False)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            'scenario_1_id != scenario_2_id AND '
            'scenario_2_id != scenario_3_id AND '
            'scenario_1_id != scenario_3_id',
            name='ck_unique_scenarios'
        ),
    )

    project = relationship("Project")
    scenario_1 = relationship("ForecastScenario", foreign_keys=[scenario_1_id])
    scenario_2 = relationship("ForecastScenario", foreign_keys=[scenario_2_id])
    scenario_3 = relationship("ForecastScenario", foreign_keys=[scenario_3_id])
    alerts = relationship("ComparisonAlert", back_populates="comparison", cascade="all, delete-orphan")


class ComparisonAlert(Base):
    __tablename__ = "comparison_alerts"

    id = Column(Integer, primary_key=True, index=True)
    comparison_id = Column(Integer, ForeignKey("scenario_comparisons.id", ondelete="CASCADE"), nullable=False, index=True)

    zone_i = Column(Integer, nullable=False)
    zone_j = Column(Integer, nullable=False)

    # OD cell values
    base_value = Column(Float)
    scenario_1_value = Column(Float)
    scenario_2_value = Column(Float)
    scenario_3_value = Column(Float)

    # REVISED v1.0.1: Adaptive alert levels
    alert_level = Column(String(10))  # 'ERROR' | 'WARNING' | 'CAUTION' | 'INFO'
    alert_reason = Column(Text)

    # Metrics used for alert determination
    max_pct_change = Column(Float)
    max_abs_change = Column(Float)
    network_pct = Column(Float)

    __table_args__ = (
        Index('ix_alert_level', 'alert_level'),
        Index('ix_comparison_alert', 'comparison_id', 'alert_level'),
    )

    comparison = relationship("ScenarioComparison", back_populates="alerts")
