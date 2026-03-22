"""
Calibration Result Data Structure
==================================

Holds complete calibration workflow results.
"""

from dataclasses import dataclass
from typing import List, Dict, Optional
import numpy as np


@dataclass
class CalibrationTestPoint:
    """Single test point in calibration curve."""

    parameter_value: float  # e.g., β = 0.05
    rmse: float
    r_squared: float
    geh_pass_percentage: float
    average_geh: float


@dataclass
class CalibrationResult:
    """Complete calibration results."""

    # Configuration
    project_id: int
    impedance_function: str  # 'exponential' or 'power'
    cost_measure: str  # 'time' or 'distance'

    # Test points
    test_points: List[CalibrationTestPoint]

    # Optimal result
    optimal_parameter: float
    optimal_rmse: float
    optimal_r_squared: float
    optimal_geh_pass: float

    # OD Matrix (optional - if you want to save)
    optimal_od_matrix: Optional[np.ndarray] = None

    def get_parameters(self) -> List[float]:
        """Get list of tested parameters."""
        return [p.parameter_value for p in self.test_points]

    def get_rmse_values(self) -> List[float]:
        """Get list of RMSE values for plotting."""
        return [p.rmse for p in self.test_points]

    def get_optimal_index(self) -> int:
        """Get index of optimal point in test_points."""
        for i, point in enumerate(self.test_points):
            if point.parameter_value == self.optimal_parameter:
                return i
        return -1  # Should not happen if data consistent
