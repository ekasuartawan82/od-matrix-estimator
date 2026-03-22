"""
Gravity Model Implementation (Prototype)
Independent implementation based on reference understanding.
"""

import numpy as np
import logging
from dataclasses import dataclass
from enum import Enum
from typing import Tuple, Dict, List, Optional

# Setup logging
logger = logging.getLogger(__name__)


class ImpedanceType(Enum):
    EXPONENTIAL = "exponential"
    POWER = "power"


@dataclass
class CalibrationResult:
    optimal_param: float
    rmse: float
    r_squared: float
    geh_pass_rate: float
    history: Dict


def calculate_exponential_impedance(
    cost_matrix: np.ndarray, beta: float, epsilon: float = 1e-300
) -> np.ndarray:
    """
    Computes f(c) = exp(-beta * cost).

    Includes checks for:
    1. Negative beta (physically invalid).
    2. Underflow (large costs -> zero likelihood).
    """
    # Defensive checks
    if beta <= 0:
        raise ValueError(f"Beta must be positive. Got {beta}.")
    if np.any(cost_matrix < 0):
        raise ValueError("Cost matrix contains negative values.")

    # Stability check: limit exponent range
    # exp(-700) is close to float64 epsilon
    exponent = -beta * cost_matrix
    min_exp = np.min(exponent)

    if min_exp < -700:
        logger.warning(
            f"Potential underflow in impedance calculation. "
            f"Min exponent: {min_exp:.2f}. "
            f"Some OD pairs will have near-zero probability."
        )

    # Compute
    impedance = np.exp(exponent)

    # Clip to epsilon to avoid true zeros which break balancing
    impedance = np.maximum(impedance, epsilon)

    return impedance


def calculate_power_impedance(
    cost_matrix: np.ndarray, alpha: float, epsilon: float = 0.001
) -> np.ndarray:
    """
    Computes f(c) = c^(-alpha).
    Handles zero-cost (intrazonal) via epsilon clipping.
    """
    if alpha <= 0:
        raise ValueError(f"Alpha must be positive. Got {alpha}.")
    if np.any(cost_matrix < 0):
        raise ValueError("Cost matrix contains negative values.")

    # Prevent division by zero for intrazonal trips (cost=0)
    # We clip cost to small epsilon
    safe_cost = np.maximum(cost_matrix, epsilon)

    impedance = np.power(safe_cost, -alpha)

    return impedance


class GravityModel:
    """
    Doubly-Constrained Gravity Model.
    Iteratively balances matrix to match Productions (O) and Attractions (D).
    """

    def __init__(self, impedance_type: ImpedanceType = ImpedanceType.EXPONENTIAL):
        self.impedance_type = impedance_type
        self.convergence_history = []

    def run(
        self,
        productions: np.ndarray,
        attractions: np.ndarray,
        cost_matrix: np.ndarray,
        parameter: float,
        max_iter: int = 100,
        tolerance: float = 0.001,
    ) -> Tuple[np.ndarray, Dict]:

        # 1. Validation
        n = len(productions)
        if len(attractions) != n:
            raise ValueError(
                f"Shape mismatch: O={len(productions)}, D={len(attractions)}"
            )
        if cost_matrix.shape != (n, n):
            raise ValueError(
                f"Cost matrix shape {cost_matrix.shape} mismatch with zones {n}"
            )

        sum_O = np.sum(productions)
        sum_D = np.sum(attractions)

        # 2. Balance Totals if needed (Furness requirement)
        if not np.isclose(sum_O, sum_D, rtol=0.01):
            logger.warning(
                f"Total O ({sum_O}) != Total D ({sum_D}). Balancing to mean."
            )
            mean_total = (sum_O + sum_D) / 2
            productions = productions * (mean_total / sum_O)
            attractions = attractions * (mean_total / sum_D)

        # 3. Compute Impedance
        if self.impedance_type == ImpedanceType.EXPONENTIAL:
            f_ij = calculate_exponential_impedance(cost_matrix, parameter)
        else:
            f_ij = calculate_power_impedance(cost_matrix, parameter)

        # 4. Initialize Balancing Factors
        # A_i = 1, B_j = 1
        A = np.ones(n)
        B = np.ones(n)

        converged = False
        final_error = 1.0

        self.convergence_history = []

        # 5. Iteration
        for k in range(max_iter):
            # Update B_j = 1 / sum(A_i * O_i * f_ij) over i
            # Denominator for B_j: sum over rows i of (A[i]*O[i]*f[i,j])
            denom_B = np.sum((A * productions)[:, np.newaxis] * f_ij, axis=0)

            # Avoid divide by zero
            denom_B = np.maximum(denom_B, 1e-12)
            B = 1.0 / denom_B

            # Update A_i = 1 / sum(B_j * D_j * f_ij) over j
            # Denominator for A_i: sum over cols j of (B[j]*D[j]*f[i,j])
            denom_A = np.sum((B * attractions)[np.newaxis, :] * f_ij, axis=1)

            denom_A = np.maximum(denom_A, 1e-12)
            A = 1.0 / denom_A

            # Compute T_ij = A_i * O_i * B_j * D_j * f_ij
            # Using broadcasting
            term1 = (A * productions)[:, np.newaxis]  # Column vector (n,1)
            term2 = (B * attractions)[np.newaxis, :]  # Row vector (1,n)
            T_matrix = term1 * term2 * f_ij

            # Check convergence
            calc_O = np.sum(T_matrix, axis=1)
            calc_D = np.sum(T_matrix, axis=0)

            err_O = np.abs(calc_O - productions) / np.maximum(productions, 1e-9)
            err_D = np.abs(calc_D - attractions) / np.maximum(attractions, 1e-9)

            curr_max_error = max(np.max(err_O), np.max(err_D))
            final_error = curr_max_error

            self.convergence_history.append({"iter": k, "error": curr_max_error})

            if curr_max_error < tolerance:
                converged = True
                break

        if not converged:
            logger.warning(
                f"Gravity model did not converge. Final error: {final_error:.4f}"
            )

        info = {
            "converged": converged,
            "iterations": k + 1,
            "final_error": final_error,
            "history": self.convergence_history,
        }

        return T_matrix, info
