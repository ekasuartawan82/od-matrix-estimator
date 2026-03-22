"""
repositories/calibration_repository.py
Calibration history data access.
"""

from typing import List, Optional, Dict, Any
import numpy as np
from od_matrix_app.database.models import CalibrationHistory
from .base import BaseRepository


class CalibrationRepository(BaseRepository[CalibrationHistory]):
    """Repository for calibration history entities."""

    def __init__(self, session=None):
        super().__init__(CalibrationHistory, session)

    def save_calibration_run(
        self,
        project_id: int,
        impedance_function: str,
        cost_measure: str,
        tested_values: List[dict],
        optimal_parameter: float,
        selected_od_matrix_id: Optional[int] = None,
    ) -> CalibrationHistory:
        """
        Save complete calibration run.

        Args:
            project_id: Project ID
            impedance_function: 'exponential', 'power', or 'tanner'
            cost_measure: 'time', 'distance', or 'generalized'
            tested_values: List of dicts with:
                [
                    {
                        'parameter': float,
                        'rmse': float,
                        'r2': float,
                        'geh_pass': float,
                        'avg_trip_length': float (optional)
                    },
                    ...
                ]
            optimal_parameter: Selected parameter value
            selected_od_matrix_id: ID of OD matrix created with optimal param

        Returns:
            CalibrationHistory: Saved entity
        """
        # Find optimal entry
        # Use simple iteration to handle potential float precision issues or direct match
        optimal_entry = next(
            (
                v
                for v in tested_values
                if np.isclose(v["parameter"], optimal_parameter, atol=1e-6)
            ),
            None,
        )

        if not optimal_entry:
            # Fallback for exact match if numpy dependency is minimal or list is simple floats
            optimal_entry = next(
                (v for v in tested_values if v["parameter"] == optimal_parameter), None
            )

        if not optimal_entry:
            raise ValueError(
                f"Optimal parameter {optimal_parameter} not found in tested_values"
            )

        # Create entity
        calibration = CalibrationHistory(
            project_id=project_id,
            impedance_function=impedance_function,
            cost_measure=cost_measure,
            tested_values=tested_values,  # SQLAlchemy JSON handles serialization
            optimal_parameter=optimal_parameter,
            optimal_rmse=optimal_entry["rmse"],
            optimal_r2=optimal_entry["r2"],
            optimal_geh_pass=optimal_entry["geh_pass"],
            selected_od_matrix_id=selected_od_matrix_id,
        )

        return self.add(calibration)

    def get_by_project(self, project_id: int) -> List[CalibrationHistory]:
        """
        Get all calibration runs for a project.
        Ordered by calibration_timestamp DESC.
        """
        return (
            self._session.query(CalibrationHistory)
            .filter(CalibrationHistory.project_id == project_id)
            .order_by(
                CalibrationHistory.calibration_timestamp.desc(),
                CalibrationHistory.id.desc(),
            )
            .all()
        )

    def get_latest(self, project_id: int) -> Optional[CalibrationHistory]:
        """Get most recent calibration for project."""
        return (
            self._session.query(CalibrationHistory)
            .filter(CalibrationHistory.project_id == project_id)
            .order_by(
                CalibrationHistory.calibration_timestamp.desc(),
                CalibrationHistory.id.desc(),
            )
            .first()
        )

    def get_by_function_type(
        self, project_id: int, impedance_function: str
    ) -> List[CalibrationHistory]:
        """
        Get calibrations filtered by impedance function.
        Ordered by calibration_timestamp DESC.
        """
        return (
            self._session.query(CalibrationHistory)
            .filter(CalibrationHistory.project_id == project_id)
            .filter(CalibrationHistory.impedance_function == impedance_function)
            .order_by(
                CalibrationHistory.calibration_timestamp.desc(),
                CalibrationHistory.id.desc(),
            )
            .all()
        )

    def get_calibration_curve(self, calibration_id: int) -> dict:
        """
        Extract calibration curve data for plotting.

        Returns:
            Dict with arrays for plotting:
            {
                'parameters': [0.01, 0.02, ...],
                'rmse': [892.3, 756.1, ...],
                'r2': [0.72, 0.79, ...],
                'geh_pass': [58.0, 65.0, ...],
                'optimal_parameter': 0.085,
                'optimal_index': 8
            }
        """
        calibration = self.get_by_id(calibration_id)
        if not calibration:
            return None

        tested = calibration.tested_values
        if not tested:
            return None

        # Extract arrays
        # Ensure tested values are sorted by parameter for plotting logic usually,
        # but we return as is from DB (assuming they were saved in order or insertion)
        # It is safer to sort them by parameter just in case
        tested_sorted = sorted(tested, key=lambda x: x["parameter"])

        parameters = [v["parameter"] for v in tested_sorted]
        rmse_values = [v["rmse"] for v in tested_sorted]
        r2_values = [v["r2"] for v in tested_sorted]
        geh_pass_values = [v["geh_pass"] for v in tested_sorted]

        # Find optimal index
        optimal_idx = next(
            (
                i
                for i, v in enumerate(tested_sorted)
                if np.isclose(v["parameter"], calibration.optimal_parameter, atol=1e-6)
            ),
            -1,
        )

        return {
            "parameters": parameters,
            "rmse": rmse_values,
            "r2": r2_values,
            "geh_pass": geh_pass_values,
            "optimal_parameter": calibration.optimal_parameter,
            "optimal_index": optimal_idx,
        }
