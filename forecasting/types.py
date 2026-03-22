from dataclasses import dataclass, field
from typing import Dict, Any, Optional

@dataclass
class EngineStats:
    """
    Base class for engine statistics.
    Uniform interface for both Furness and DCGR statistics.
    """
    converged: bool
    iterations: int
    final_error: float
    # Additional dynamic stats allowed (e.g. seeding info)

@dataclass
class ForecastResult:
    """
    Service return type (DTO).
    Represents the outcome of a forecasting run, decoupled from database schema.
    
    CRITICAL SAFETY RULE:
    This DTO must hold PRIMITIVES ONLY (int, float, bool, dict).
    NEVER store SQLAlchemy ORM objects (e.g. ODMatrix, Zone) here to prevent 
    DetachedInstanceError when passed across threads.
    """
    scenario_id: int
    result_matrix_id: int  # ID of the persisted ODMatrix record
    stats: Dict[str, Any]  # Dictionary representation of engine stats
    execution_time: float
    converged: bool
    
    # Optional metrics populated if requested/available
    improvement_metrics: Optional[Dict[str, float]] = None
    validation_summary: Optional[Dict[str, Any]] = None
