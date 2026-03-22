"""
Validation Metrics Implementation
Calculates standard transportation planning validity metrics.
"""

import numpy as np
from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass
class ValidationStats:
    geh_avg: float
    geh_max: float
    geh_pass_rate: float
    rmse: float
    r_squared: float
    count: int


def calculate_geh(model_vol: float, obs_vol: float) -> float:
    """
    Calculates GEH statistic for a single pair.
    GEH = sqrt( 2(M-C)^2 / (M+C) )
    """
    if model_vol < 0 or obs_vol < 0:
        raise ValueError("Volumes must be non-negative")

    numerator = 2 * (model_vol - obs_vol) ** 2
    denominator = model_vol + obs_vol

    if denominator == 0:
        return 0.0  # Both zero match perfectly

    return np.sqrt(numerator / denominator)


def calculate_metrics(
    model_flows: np.ndarray, obs_flows: np.ndarray
) -> ValidationStats:
    """
    Computes comprehensive validation metrics.
    Inputs are flat arrays of matched link flows.
    """
    if len(model_flows) != len(obs_flows):
        raise ValueError("Length mismatch between model and observed flows")

    if len(model_flows) == 0:
        return ValidationStats(0, 0, 0, 0, 0, 0)

    # 1. GEH
    # Vectorized calculation
    num = 2 * (model_flows - obs_flows) ** 2
    den = model_flows + obs_flows

    # Handle zero denominator
    with np.errstate(divide="ignore", invalid="ignore"):
        geh_values = np.sqrt(num / den)
        geh_values[den == 0] = 0.0

    geh_pass_count = np.sum(geh_values < 5.0)
    geh_pass_rate = (geh_pass_count / len(model_flows)) * 100.0

    # 2. RMSE
    mse = np.mean((model_flows - obs_flows) ** 2)
    rmse = np.sqrt(mse)

    # 3. R-Squared
    mean_obs = np.mean(obs_flows)
    ss_tot = np.sum((obs_flows - mean_obs) ** 2)
    ss_res = np.sum((obs_flows - model_flows) ** 2)

    if ss_tot == 0:
        r_sq = 1.0 if ss_res == 0 else 0.0
    else:
        r_sq = 1 - (ss_res / ss_tot)

    return ValidationStats(
        geh_avg=float(np.mean(geh_values)),
        geh_max=float(np.max(geh_values)),
        geh_pass_rate=float(geh_pass_rate),
        rmse=float(rmse),
        r_squared=float(r_sq),
        count=len(model_flows),
    )
