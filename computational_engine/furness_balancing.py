"""
Furness Balancing (Iterative Proportional Fitting) Implementation
Prototype version.
"""

import numpy as np
import logging
from dataclasses import dataclass
from typing import Optional, Dict, List

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class BalancingResult:
    balanced_matrix: np.ndarray
    converged: bool
    iterations: int
    final_error: float
    history: List[Dict]


def furness_balance(
    matrix: np.ndarray,
    target_origins: np.ndarray,
    target_destinations: np.ndarray,
    max_iter: int = 100,
    tolerance: float = 0.001,
    # New Arguments for Phase 6 Fixes
    cost_matrix: Optional[np.ndarray] = None,
    seed_beta: Optional[float] = None, # Changed to Optional for auto-calibration
    stagnation_tolerance: float = 1e-9 # Configurable threshold
) -> BalancingResult:
    """
    Balances a matrix to match target row (Origin) and column (Destination) sums.
    
    Args:
        cost_matrix: Optional cost/distance matrix for Gravity-based seeding of zero rows/cols.
        seed_beta: Beta parameter for gravity seeding. If None, auto-calibrated from cost_matrix.
        stagnation_tolerance: Std dev threshold for detecting stagnation.
    """

    # 1. Validation
    rows, cols = matrix.shape
    if rows != cols:
        raise ValueError("Matrix must be square.")

    n = rows

    # Check consistency of targets
    sum_O = np.sum(target_origins)
    sum_D = np.sum(target_destinations)

    if not np.isclose(sum_O, sum_D, rtol=0.001):
        raise ValueError(
            f"Target sums mismatch. Rows: {sum_O}, Cols: {sum_D}. "
            "Must be equal for balancing."
        )

    # Work on a copy
    T = matrix.copy().astype(float)

    # 1.5 Input Validation & Auto-Calibration (Phase 6 Fixes)
    if cost_matrix is not None:
        if cost_matrix.shape != matrix.shape:
            raise ValueError(f"cost_matrix shape {cost_matrix.shape} mismatch with matrix {matrix.shape}")
        if np.any(np.isnan(cost_matrix)):
            logger.warning("cost_matrix contains NaN. Seeding will fallback to uniform.")
            cost_matrix = None
        elif np.any(cost_matrix < 0):
             raise ValueError("cost_matrix cannot contain negative values.")

    # Auto-calibrate seed_beta if needed
    effective_beta = 0.1 # Default fallback
    if cost_matrix is not None:
        if seed_beta is not None:
            effective_beta = seed_beta
        else:
            # Auto-calibrate logic
            non_zero_mask = T > 0
            if non_zero_mask.sum() > 5:
                # Estimate based on median: T ~ exp(-beta * C) => log(T) ~ -beta * C => beta ~ -log(T)/C
                # Using medians for robustness against outliers
                med_trips = np.median(T[non_zero_mask])
                med_cost = np.median(cost_matrix[non_zero_mask])
                if med_cost > 1e-6:
                     effective_beta = max(0.001, -np.log(med_trips) / med_cost) if med_trips < 1 else max(0.001, 1.0 / med_cost)
                     logger.info(f"Auto-calibrated seed_beta: {effective_beta:.4f} (med_cost={med_cost:.2f})")
            else:
                 logger.info("Insufficient data for auto-calibration. Using default beta=0.1")

    # 2. Handle Zero Rows/Cols (Initialization)
    # If a row is all zeros but has a target > 0, we must seed it with values
    # otherwise it will stay zero forever.
    row_sums = T.sum(axis=1)
    zero_rows = np.where(row_sums == 0)[0]
    for r in zero_rows:
        if target_origins[r] > 0:
            # Fallback Seeding Logic (Phase 6 Fix)
            # If cost matrix available, use Gravity approach. Else uniform.
            if cost_matrix is not None:
                # Gravity seeding: T = O_r * (exp(-beta * C_rj) / sum(exp))
                costs = cost_matrix[r, :]
                friction = np.exp(-effective_beta * costs)
                if friction.sum() > 0:
                    T[r, :] = target_origins[r] * (friction / friction.sum())
                    logger.debug(f"Seeded row {r} using Gravity (beta={effective_beta:.3f})")
                else:
                    T[r, :] = target_origins[r] / n # Fallback if friction sum is 0
            else:
                logger.warning(f"Seeding zero-row {r} with UNIFORM values (No cost matrix provided).")
                T[r, :] = target_origins[r] / n

    col_sums = T.sum(axis=0)
    zero_cols = np.where(col_sums == 0)[0]
    for c in zero_cols:
        if target_destinations[c] > 0:
            if cost_matrix is not None:
                costs = cost_matrix[:, c]
                friction = np.exp(-effective_beta * costs)
                if friction.sum() > 0:
                    T[:, c] = target_destinations[c] * (friction / friction.sum())
                    logger.debug(f"Seeded col {c} using Gravity")
                else:
                    T[:, c] = target_destinations[c] / n
            else:
                logger.warning(f"Seeding zero-col {c} with UNIFORM values.")
                T[:, c] = target_destinations[c] / n

    # 3. Iteration
    history = []
    converged = False
    final_error = 1.0

    for k in range(max_iter):

        # Row Balancing
        # Multiply row i by (Target_i / Current_i)
        curr_rows = T.sum(axis=1)
        # Avoid divide by zero
        # If curr is 0, scaling factor is 0 (unless we seeded it above, so it shouldn't be 0 if target > 0)

        # Vectorized scaling
        # We need to handle the case where curr_row is 0.
        # If target is 0, factor is 0. If target > 0, we have a problem (seeded above).

        with np.errstate(divide="ignore", invalid="ignore"):
            row_factors = target_origins / curr_rows
            row_factors[~np.isfinite(row_factors)] = 0.0  # Handle 0/0 or x/0

        T = T * row_factors[:, np.newaxis]

        # Column Balancing
        # Multiply column j by (Target_j / Current_j)
        curr_cols = T.sum(axis=0)
        with np.errstate(divide="ignore", invalid="ignore"):
            # If current sum is 0, we can't scale it. Ideally it was seeded if target > 0.
            # If target==0 and curr==0, factor=0/0=nan -> 0 (correct)
            col_factors = target_destinations / curr_cols
            col_factors[~np.isfinite(col_factors)] = 0.0

        T = T * col_factors[np.newaxis, :]

        # Check Convergence
        curr_rows = T.sum(axis=1)
        curr_cols = T.sum(axis=0)

        err_rows = np.abs(curr_rows - target_origins) / np.maximum(target_origins, 1e-9)
        err_cols = np.abs(curr_cols - target_destinations) / np.maximum(
            target_destinations, 1e-9
        )

        max_err = max(np.max(err_rows), np.max(err_cols))
        final_error = max_err

        history.append({"iter": k, "error": max_err})

        # Convergence Check: Max absolute relative error < tolerance
        # AND Absolute Error Sum Check (Phase 6 Fix - Dynamic Threshold)
        abs_row_err = np.abs(curr_rows - target_origins).sum()
        abs_col_err = np.abs(curr_cols - target_destinations).sum()
        
        # Scale threshold based on total volume (0.01% of total or 1.0 trip minimum)
        total_volume = sum_O 
        abs_threshold = max(total_volume * 0.0001, 1.0)

        if max_err < tolerance and abs_row_err < abs_threshold and abs_col_err < abs_threshold:
            converged = True
            break

        # Check Stagnation/Divergence
        if k > 10:
            recent_errors = [h["error"] for h in history[-5:]]
            if np.std(recent_errors) < stagnation_tolerance:
                logger.warning(f"Furness stagnated at iter {k} (std < {stagnation_tolerance}). Stopping.")
                break
            if recent_errors[-1] > recent_errors[0] * 1.5:
                # Divergence check
                logger.error("Furness diverging! Stopping.")
                break

    if not converged:
        logger.warning(
            f"Furness did not converge in {max_iter} iterations. Final error: {final_error}"
        )

    return BalancingResult(
        balanced_matrix=T,
        converged=converged,
        iterations=k + 1,
        final_error=final_error,
        history=history,
    )
