"""
Update Result Dataclasses
=========================

Data structures for Maximum Entropy matrix updating results.
"""

from dataclasses import dataclass
from typing import List, Optional
import numpy as np


@dataclass
class IterationMetrics:
    """Metrics for single ME iteration."""

    iteration: int
    rmse: float
    r_squared: float
    geh_pass_percentage: float
    average_geh: float
    learning_rate: float


@dataclass
class UpdateResult:
    """Complete ME update results."""

    # Metadata
    project_id: int
    prior_matrix_id: int
    prior_matrix_name: str

    # Updated matrix
    updated_matrix: np.ndarray  # The result

    # Iteration history
    iteration_history: List[IterationMetrics]

    # Before metrics
    prior_rmse: float
    prior_r_squared: float
    prior_geh_pass: float

    # After metrics
    final_rmse: float
    final_r_squared: float
    final_geh_pass: float

    # Improvement
    rmse_improvement_pct: float
    r2_improvement_pct: float
    geh_improvement_pts: float

    # Convergence info
    converged: bool
    final_iteration: int
    convergence_reason: str  # "converged", "max_iterations", "cancelled"

    # Parameters used
    parameters: dict

    # Status
    success: bool = False

    @property
    def improvement_achieved(self) -> bool:
        """Check if RMSE actually improved."""
        return self.rmse_improvement_pct > 0
    
    @property
    def summary(self) -> str:
        """Human-readable summary."""
        status = "✓ Success" if self.success else "✗ Failed"
        conv = "Converged" if self.converged else "Did not converge"
        return (
            f"{status} | {conv} ({self.convergence_reason}) | "
            f"RMSE: {self.prior_rmse:.2f} -> {self.final_rmse:.2f} "
            f"({self.rmse_improvement_pct:+.1f}%)"
        )
