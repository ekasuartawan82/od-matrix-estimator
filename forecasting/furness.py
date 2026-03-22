
"""
Furness-based OD Matrix Forecasting
====================================

Implements Iterative Proportional Fitting with Zero-Cell Seeding for forecasting.

Mathematical Foundation:
- Zero-Cell Seeding: Ortúzar & Willumsen (2011), Section 5.3.2
- Furness Balancing: Reuses Phase 1 computational_engine

Architecture:
- Thin wrapper around existing furness_balance()
- Single responsibility: Handle zero-cell seeding
- DRY principle: No code duplication
"""

import logging
import numpy as np
from typing import Dict, Tuple, Optional, List, Union, Any
from dataclasses import dataclass

# Import Phase 1 engine (REUSE!)
from od_matrix_app.computational_engine.furness_balancing import furness_balance

logger = logging.getLogger(__name__)


@dataclass
class FurnessStats:
    """Extended stats including seeding information."""
    converged: bool
    iterations: int
    final_error: float
    zero_cells_seeded: int
    total_seeded_trips: float
    seeding_epsilon: float
    # Phase 1 stats (history of iteration dicts)
    convergence_history: List[Dict[str, Union[int, float]]]
    rmse_history: Optional[List[float]] = None 


class FurnessForecasting:
    """
    Furness-based forecasting with zero-cell seeding.
    
    Usage:
        forecaster = FurnessForecasting(epsilon=10.0)
        result, stats = forecaster.run(base_matrix, target_P, target_A)
    """
    
    def __init__(self, epsilon: float = 10.0):
        """
        Initialize forecaster.
        
        Args:
            epsilon: Seeding parameter for zero cells
                    Typical range: 1-20 for urban models
                    Higher = more aggressive seeding
        """
        if epsilon <= 0:
            raise ValueError(f"epsilon must be positive, got {epsilon}")
        if epsilon > 100:
            logger.warning(f"epsilon={epsilon} is unusually high (typical: 1-20)")
            
        self.epsilon = epsilon
        
    def run(
        self, 
        base_matrix: np.ndarray,
        target_productions: np.ndarray,
        target_attractions: np.ndarray,
        tolerance: float = 0.001,
        max_iterations: int = 100
    ) -> Tuple[np.ndarray, FurnessStats]:
        """
        Run Furness forecasting with zero-cell seeding.
        
        Process:
        1. Identify zero cells with growth potential
        2. Seed using Ortúzar & Willumsen formula
        3. Apply Phase 1 Furness balancing
        4. Return result + augmented stats
        
        Args:
            base_matrix: Base year OD matrix (n×n)
            target_productions: Future year row targets (n,)
            target_attractions: Future year column targets (n,)
            tolerance: Convergence tolerance (default 0.001)
            max_iterations: Maximum Furness iterations (default 100)
            
        Returns:
            (result_matrix, stats): Balanced matrix and convergence info
            
        Raises:
            ValueError: If inputs invalid or convergence fails
        """
        # 1. Input validation
        if params_error := self._validate_inputs(base_matrix, target_productions, target_attractions):
            raise ValueError(params_error)
        
        # 2. Zero-cell seeding
        seeded_matrix, seeding_info = self._seed_zero_cells(
            base_matrix, target_productions, target_attractions
        )
        
        # 3. Call Phase 1 furness_balance (REUSE!)
        phase1_result = furness_balance(
            matrix=seeded_matrix,
            target_origins=target_productions,
            target_destinations=target_attractions,
            tolerance=tolerance,
            max_iter=max_iterations
        )
        
        # 4. Augment stats with seeding info
        stats = FurnessStats(
            converged=phase1_result.converged,
            iterations=phase1_result.iterations,
            final_error=phase1_result.final_error,
            zero_cells_seeded=seeding_info['count'],
            total_seeded_trips=seeding_info['total_trips'],
            seeding_epsilon=self.epsilon,
            convergence_history=phase1_result.history
        )
        
        return phase1_result.balanced_matrix, stats
        
    def _validate_inputs(self, matrix, P, A) -> Optional[str]:
        rows, cols = matrix.shape
        if rows != cols:
            return "Matrix must be square"
        if len(P) != rows or len(A) != cols:
            return "Target dimensions mismatch matrix size"
        if np.any(matrix < 0):
            return "Matrix contains negative values"
        
        sum_P = np.sum(P)
        sum_A = np.sum(A)
        diff = abs(sum_P - sum_A)
        diff_pct = diff / max(sum_P, 1e-9) * 100
        
        if diff_pct > 1.0: # 1% tolerance for targets input
             return (
                f"Target imbalance {diff_pct:.2f}% exceeds 1% tolerance.\n"
                f"Total Productions: {sum_P:.2f}\n"
                f"Total Attractions: {sum_A:.2f}\n"
                f"Please balance targets or increase tolerance."
            )
        return None

    def _seed_zero_cells(
        self,
        matrix: np.ndarray,
        target_P: np.ndarray,
        target_A: np.ndarray
    ) -> Tuple[np.ndarray, Dict]:
        """
        Seed zero cells using Ortúzar & Willumsen formula.
        
        Formula:
            Seed_ij = ε × (P_i × A_j) / (ΣP)²
            
        Only seeds cells where:
        - T_ij^base = 0 (currently no trips)
        - P_i^future > 0 (origin has future demand)
        - A_j^future > 0 (destination has future demand)
        
        Args:
            matrix: Base matrix
            target_P: Future productions
            target_A: Future attractions
            
        Returns:
            (seeded_matrix, info_dict):
                seeded_matrix: Matrix with zero cells seeded
                info_dict: {'count': n_seeded, 'total_trips': sum_seeds}
        """
        n_zones = matrix.shape[0]
        seeded = matrix.copy().astype(float)
        total_P = target_P.sum()
        
        # Avoid division by zero
        if total_P == 0:
             return seeded, {'count': 0, 'total_trips': 0.0}

        zero_cells_count = 0
        total_seeded = 0.0
        
        # Pre-calculate factor to avoid recomputing in loop
        # Formula: Seed = epsilon * P * A / (Total^2)
        # Factor = epsilon / (Total^2)
        # Seed = Factor * P * A
        base_factor = self.epsilon / (total_P ** 2)
        
        for i in range(n_zones):
            for j in range(n_zones):
                # Identify candidates: Zero base trips, but future potential
                if matrix[i,j] == 0 and target_P[i] > 0 and target_A[j] > 0:
                    
                    seed_value = base_factor * target_P[i] * target_A[j]
                    
                    seeded[i,j] = seed_value
                    zero_cells_count += 1
                    total_seeded += seed_value
        
        if zero_cells_count > 0:
            logger.info(
                f"Zero-cell seeding: {zero_cells_count} cells, "
                f"{total_seeded:.4f} total trips ({total_seeded/total_P*100:.6f}%)"
            )
            
            # Safety check logging
            if total_seeded / total_P > 0.01:
                logger.warning(
                    f"Seeded trips = {total_seeded/total_P*100:.2f}% of total. "
                    f"Consider reducing epsilon (current: {self.epsilon})"
                )
        
        return seeded, {'count': zero_cells_count, 'total_trips': total_seeded}
