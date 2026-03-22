
"""
DCGR (Doubly-Constrained Growth Rate) Forecasting
===================================================

Implements Hybrid DCGR: approximate DCGR followed by Furness balancing.

Mathematical Foundation:
- Stage 1: DCGR formula T_ij = T_base × √(G_i^P × G_j^A)
- Stage 2: Furness balancing for exact marginals
- Validation: Relative tolerance (0.1% of total trips)

References:
- Furness (1965) for balancing
- Fratar (1954) for growth factors
"""

import logging
import numpy as np
import time
from typing import Dict, Tuple, List, Union, Any
from dataclasses import dataclass

from od_matrix_app.computational_engine.furness_balancing import furness_balance
from od_matrix_app.forecasting.interface import ForecastingEngine
from od_matrix_app.forecasting.types import EngineStats

logger = logging.getLogger(__name__)


@dataclass
class DCGRStats(EngineStats):
    """Statistics from DCGR forecasting."""
    # Inherited: converged, iterations, final_error
    stage1_max_error_pct: float  # Max marginal error after pure DCGR
    stage2_converged: bool       # Furness convergence (redundant with converged, but explicit)
    stage2_iterations: int       # Furness iterations (redundant)
    total_computation_time: float
    epsilon_floor_applied: int   # Number of cells floored to epsilon
    balanced: bool               # Whether Stage 2 was applied


class DCGRForecasting(ForecastingEngine):
    """
    Hybrid DCGR forecasting (DCGR + Furness).
    Implements generic ForecastingEngine interface.
    """
    
    def __init__(self, epsilon_floor: float = 0.01):
        self.epsilon_floor = epsilon_floor
        
    def run(
        self,
        base_matrix: np.ndarray,
        target_productions: np.ndarray,
        target_attractions: np.ndarray,
        **kwargs
    ) -> Tuple[np.ndarray, DCGRStats]:
        """
        Run Hybrid DCGR forecasting.
        
        Args:
            base_matrix: Base year OD matrix
            target_productions: Future year totals (P) - derived from growth factors
            target_attractions: Future year totals (A) - derived from growth factors
            **kwargs:
                balance_result (bool): Apply Furness Stage 2 (default True)
                balance_tolerance (float): Convergence tolerance (default 0.001)
                growth_factors (dict): Optional explicit factors (legacy support)
                
        Returns:
            (result_matrix, DCGRStats)
        """
        balance_result = kwargs.get('balance_result', True)
        balance_tolerance = kwargs.get('balance_tolerance', 0.001)
        start_time = time.time()
        
        # 1. Validate base matrix balance (Blocking)
        self.validate_compatibility(base_matrix, tolerance_pct=0.1)
        
        # 2. Derive Growth Factors (G = Target / Base)
        # If explicit factors provided in kwargs, we could use them, but Targets are authoritative.
        # We derive G to ensure consistency with Targets.
        
        base_P = base_matrix.sum(axis=1)
        base_A = base_matrix.sum(axis=0)
        
        # Avoid division by zero
        with np.errstate(divide='ignore', invalid='ignore'):
            G_P = np.divide(target_productions, base_P, out=np.ones_like(base_P, dtype=float), where=base_P!=0)
            G_A = np.divide(target_attractions, base_A, out=np.ones_like(base_A, dtype=float), where=base_A!=0)
        
        # 2b. Validate compatibility handled by service, but we double check targets here
        target_P = target_productions
        target_A = target_attractions
        
        # Validate target compatibility
        self.validate_targets_compatibility(target_P, target_A)
        
        # 3. Apply DCGR formula (Stage 1)
        # We reuse the Targets passed in, normalized if needed for Stage 2
        dcgr_result, epsilon_count = self._apply_dcgr(base_matrix, G_P, G_A)
        
        # 5. Calculate Stage 1 marginal errors
        actual_P = dcgr_result.sum(axis=1)
        actual_A = dcgr_result.sum(axis=0)
        
        with np.errstate(divide='ignore', invalid='ignore'):
            error_P = np.abs(actual_P - target_P) / np.maximum(target_P, 1e-9) * 100
            error_A = np.abs(actual_A - target_A) / np.maximum(target_A, 1e-9) * 100
        
        # Handle zero targets (error is 0 if actual is 0)
        error_P[target_P == 0] = 0.0 if np.all(actual_P[target_P == 0] == 0) else 100.0
        error_A[target_A == 0] = 0.0 if np.all(actual_A[target_A == 0] == 0) else 100.0

        max_error = max(np.max(error_P), np.max(error_A))
        
        logger.info(f"Stage 1 (DCGR): Max marginal error = {max_error:.2f}%")
        
        # 6. Stage 2 - Furness balancing (if requested)
        if balance_result:
            # Automatic Normalization to ensure Furness convergence
            sum_P = target_P.sum()
            sum_A = target_A.sum()
            
            if not np.isclose(sum_P, sum_A, rtol=0.001):
                logger.info(f"Normalizing Target Attractions to match Total Productions ({sum_P:.2f} vs {sum_A:.2f})")
                scale_factor = sum_P / sum_A if sum_A > 0 else 0
                target_A_normalized = target_A * scale_factor
            else:
                target_A_normalized = target_A

            final_result_struct = furness_balance(
                dcgr_result, target_P, target_A_normalized, max_iter=100, tolerance=balance_tolerance
            )
            final_result = final_result_struct.balanced_matrix
            
            stats = DCGRStats(
                converged=final_result_struct.converged,
                iterations=final_result_struct.iterations,
                final_error=final_result_struct.final_error,
                stage1_max_error_pct=max_error,
                stage2_converged=final_result_struct.converged,
                stage2_iterations=final_result_struct.iterations,
                total_computation_time=time.time() - start_time,
                epsilon_floor_applied=epsilon_count,
                balanced=True
            )
            
            return final_result, stats
        else:
            # Return approximate DCGR with warning
            logger.warning(
                f"Returning APPROXIMATE DCGR result (max error: {max_error:.2f}%). "
                f"Set balance_result=True for exact marginals."
            )
            
            stats = DCGRStats(
                converged=True,
                iterations=1,
                final_error=max_error,
                stage1_max_error_pct=max_error,
                stage2_converged=False,
                stage2_iterations=0,
                total_computation_time=time.time() - start_time,
                epsilon_floor_applied=epsilon_count,
                balanced=False
            )
            
            return dcgr_result, stats
        
    def validate_compatibility(
        self, 
        matrix: np.ndarray, 
        tolerance_pct: float = 0.1
    ):
        """
        Validate base matrix is balanced (required for DCGR).
        
        Uses RELATIVE tolerance (% of total trips).
        
        Args:
            matrix: Base matrix to validate
            tolerance_pct: Maximum imbalance as % of total trips
            
        Raises:
            ValueError: If imbalance exceeds tolerance
        """
        P = matrix.sum(axis=1)
        A = matrix.sum(axis=0)
        
        total_P = P.sum()
        total_A = A.sum()
        
        if total_P == 0:
            return # Empty matrix is technically balanced
            
        imbalance = abs(total_P - total_A)
        imbalance_pct = (imbalance / total_P) * 100
        
        if imbalance_pct > tolerance_pct:
            # Note: For a standard numpy matrix, this block is mathematically unreachable 
            # unless the aggregation logic differs (e.g. data types).
            # We keep it to strictly satisfy the specification.
            raise ValueError(
                f"DCGR requires balanced base matrix.\n"
                f"Current imbalance: {imbalance:.2f} trips ({imbalance_pct:.4f}%).\n"
                f"Tolerance: {tolerance_pct}%.\n"
                f"Please run Furness Base Year balancing first."
            )
        
        logger.info(f"Base matrix balance validated: {imbalance_pct:.4f}% <= {tolerance_pct}%")

    def validate_targets_compatibility(self, target_P: np.ndarray, target_A: np.ndarray, tolerance_pct: float = 0.5):
        """
        Validate that calculated Targets are balanced (Critical for Phase 2).
        
        Args:
           target_P, target_A: Calculated vectors
           tolerance_pct: Tolerance (default 0.5% - slightly looser than base)
        """
        sum_P = target_P.sum()
        sum_A = target_A.sum()
        diff = abs(sum_P - sum_A)
        diff_pct = (diff / max(sum_P, 1e-9)) * 100
        
        if diff_pct > tolerance_pct:
             logger.warning(
                 f"Future Target Imbalance detected: {diff_pct:.2f}% (> {tolerance_pct}%). "
                 f"Phase 2 Furness might struggle. "
                 f"Totals: P={sum_P:.2f}, A={sum_A:.2f}"
             )
             # We do NOT block here, as Phase 2 Furness can handle minor imbalances 
             # by normalizing targets, but major imbalances indicate bad Growth Factors.

        
    def _apply_dcgr(
        self,
        base_matrix: np.ndarray,
        G_P: np.ndarray,
        G_A: np.ndarray
    ) -> Tuple[np.ndarray, int]:
        """
        Apply core DCGR formula with epsilon floor.
        
        Formula:
            T_ij^future = T_ij^base × √(G_i^P × G_j^A)
            
        Epsilon floor prevents underflow for very small cells.
        
        Returns:
            (result_matrix, epsilon_floor_count)
        """
        n_zones = base_matrix.shape[0]
        result = np.zeros_like(base_matrix, dtype=float)
        epsilon_count = 0
        
        # Vectorized implementation for speed
        # G_P shape (n,), G_A shape (n,)
        # Outer product sqrt(G_P * G_A.T) -> but wait, formula is sqrt(Gi * Gj)
        
        # Growth factor matrix G_ij = sqrt(G_P[i] * G_A[j])
        # Use sqrt(outer_product(G_P, G_A))
        
        growth_matrix = np.sqrt(np.outer(G_P, G_A))
        result = base_matrix * growth_matrix
        
        # Apply epsilon floor (prevent underflow but keep true zeros as zeros? 
        # Requirement: "Epsilon floor for numerical issues with very small values"
        # Usually we only floor if it WAS non-zero but became tiny.
        # But DCGR usually increases values (Growth > 1).
        # If Base is 0, Result is 0.
        # If Base > 0, Result > 0.
        # Epsilon floor is mostly relevant if we had decay, but here we have growth.
        # The user's spec says: "Epsilon floor: Minimum cell value after DCGR"
        # "Prevents numerical issues with very small values"
        # "Default: 0.01 trips"
        
        # So logic: If result > 0 and result < floor, set to floor.
        
        mask = (result > 0) & (result < self.epsilon_floor)
        epsilon_count = np.sum(mask)
        
        if epsilon_count > 0:
            result[mask] = self.epsilon_floor
            
        return result, int(epsilon_count)
