"""
utils/validation_adapter.py
Adapter for integrating Phase 1 ValidationMetrics with Phase 2 persistence.
"""

import numpy as np
from typing import Dict, List, Tuple, Any


class ValidationAdapter:
    """
    Adapter to convert Phase 1 validation output to Phase 2 format.

    Phase 1 computational engine produces raw metrics.
    Phase 2 persistence layer needs structured format with link details.
    """

    @staticmethod
    def adapt_validation_results(
        observed_volumes: np.ndarray,
        modeled_volumes: np.ndarray,
        link_ids: List[int],
        link_names: List[str] = None,
    ) -> Tuple[dict, List[dict]]:
        """
        Convert raw validation data to Phase 2 format.

        Args:
            observed_volumes: Array of observed traffic counts
            modeled_volumes: Array of modeled volumes from assignment
            link_ids: List of link IDs corresponding to volumes
            link_names: Optional list of link names

        Returns:
            Tuple of (validation_stats, link_results):
            - validation_stats: Dict with overall metrics
            - link_results: List of per-link comparisons
        """
        # Ensure inputs are numpy arrays
        observed_volumes = np.array(observed_volumes, dtype=float)
        modeled_volumes = np.array(modeled_volumes, dtype=float)

        if link_names is None:
            link_names = [f"Link {lid}" for lid in link_ids]

        # Calculate overall statistics
        rmse = ValidationAdapter._calculate_rmse(observed_volumes, modeled_volumes)
        r_squared = ValidationAdapter._calculate_r_squared(
            observed_volumes, modeled_volumes
        )
        percent_rmse = ValidationAdapter._calculate_percent_rmse(rmse, observed_volumes)

        # Calculate link-level results
        link_results = []
        geh_values = []

        for i, (obs, mod, lid, name) in enumerate(
            zip(observed_volumes, modeled_volumes, link_ids, link_names)
        ):
            geh = ValidationAdapter._calculate_geh(obs, mod)
            geh_values.append(geh)

            error = mod - obs
            # Handle percentage error division by zero
            percent_error = (error / obs * 100.0) if obs > 0 else 0.0

            # Determine status
            if geh < 5.0:
                status = "pass"
            elif geh < 10.0:
                status = "caution"
            else:
                status = "fail"

            link_results.append(
                {
                    "link_id": int(lid),
                    "link_name": name,
                    "observed": float(obs),
                    "modeled": float(mod),
                    "error": float(error),
                    "percent_error": float(percent_error),
                    "geh": float(geh),
                    "status": status,
                }
            )

        # Calculate GEH pass percentage
        geh_pass_count = sum(1 for geh in geh_values if geh < 5.0)
        geh_pass_percentage = (
            (geh_pass_count / len(geh_values) * 100.0) if geh_values else 0.0
        )

        validation_stats = {
            "rmse": float(rmse),
            "r_squared": float(r_squared),
            "percent_rmse": float(percent_rmse),
            "geh_pass_percentage": float(geh_pass_percentage),
            "geh_avg": float(np.mean(geh_values)) if geh_values else 0.0,
            "geh_max": float(np.max(geh_values)) if geh_values else 0.0,
        }

        return validation_stats, link_results

    @staticmethod
    def _calculate_rmse(observed: np.ndarray, modeled: np.ndarray) -> float:
        """Calculate Root Mean Square Error."""
        if len(observed) == 0:
            return 0.0
        mse = np.mean((observed - modeled) ** 2)
        return float(np.sqrt(mse))

    @staticmethod
    def _calculate_r_squared(observed: np.ndarray, modeled: np.ndarray) -> float:
        """Calculate R-squared goodness of fit."""
        if len(observed) == 0:
            return 0.0

        mean_obs = np.mean(observed)
        ss_total = np.sum((observed - mean_obs) ** 2)

        if ss_total == 0:
            # If variance of observed is 0 (all values same), R2 is 0 or undefined.
            # Returning 0 indicates model explains none of the variance (which is 0 anyway).
            return 0.0

        ss_residual = np.sum((observed - modeled) ** 2)
        r_squared = 1.0 - (ss_residual / ss_total)

        return float(r_squared)

    @staticmethod
    def _calculate_percent_rmse(rmse: float, observed: np.ndarray) -> float:
        """Calculate RMSE as percentage of mean observed."""
        if len(observed) == 0:
            return 0.0
        mean_obs = np.mean(observed)
        return float(rmse / mean_obs * 100.0) if mean_obs != 0 else 0.0

    @staticmethod
    def _calculate_geh(observed: float, modeled: float) -> float:
        """
        Calculate GEH (Geoffrey E. Havers) statistic.

        Formula: GEH = sqrt(2 * (modeled - observed)² / (modeled + observed))
        """
        denominator = modeled + observed
        if denominator == 0:
            return 0.0

        numerator = 2.0 * ((modeled - observed) ** 2)
        return float(np.sqrt(numerator / denominator))
