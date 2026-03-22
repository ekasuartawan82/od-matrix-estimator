"""
repositories/od_matrix_repository.py
OD Matrix data access.
"""

import numpy as np
import json
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import defer
from od_matrix_app.database.models import ODMatrix
from .base import BaseRepository


class ODMatrixRepository(BaseRepository[ODMatrix]):
    """Repository for OD Matrix entities."""

    def __init__(self, session=None):
        super().__init__(ODMatrix, session)

    def get_by_project(self, project_id: int) -> List[ODMatrix]:
        """Get all matrices for project."""
        return (
            self._session.query(ODMatrix)
            .filter(ODMatrix.project_id == project_id)
            .order_by(ODMatrix.created_at.desc(), ODMatrix.id.desc())
            .all()
        )

    def get_latest_final(self, project_id: int) -> Optional[ODMatrix]:
        """Get latest 'final' or 'posterior' matrix."""
        # Assuming 'target' or 'posterior' means final.
        return (
            self._session.query(ODMatrix)
            .filter(ODMatrix.project_id == project_id)
            .filter(ODMatrix.matrix_type.in_(["posterior", "target", "final"]))
            .order_by(ODMatrix.created_at.desc(), ODMatrix.id.desc())
            .first()
        )

    def save_from_numpy(
        self,
        project_id: int,
        matrix: np.ndarray,
        matrix_type: str,
        method_used: str = None,
        parameters: Dict[str, Any] = None,
    ) -> ODMatrix:
        """Save NumPy array as ODMatrix."""
        od_matrix = ODMatrix(
            project_id=project_id,
            matrix_type=matrix_type,
            method_used=method_used,
            parameters=parameters,
        )
        od_matrix.set_matrix_from_numpy(matrix)

        return self.add(od_matrix)

    def get_matrix_as_numpy(self, od_matrix_id: int) -> np.ndarray:
        """Get NumPy array for specific matrix."""
        od_matrix = self.get_by_id(od_matrix_id)
        if not od_matrix:
            raise ValueError(f"OD Matrix {od_matrix_id} not found")
        return od_matrix.get_matrix_as_numpy()

    def compare_matrices(self, matrix_id_1: int, matrix_id_2: int) -> dict:
        """
        Compare two OD matrices and return detailed comparison.
        """
        m1 = self.get_by_id(matrix_id_1)
        m2 = self.get_by_id(matrix_id_2)

        if not m1 or not m2:
            raise ValueError(
                f"One or both matrices not found: {matrix_id_1}, {matrix_id_2}"
            )

        arr1 = m1.get_matrix_as_numpy()
        arr2 = m2.get_matrix_as_numpy()

        # Ensure shapes match
        if arr1.shape != arr2.shape:
            raise ValueError(
                f"Matrix comparison failed: Shapes differ {arr1.shape} vs {arr2.shape}"
            )

        diff = arr2 - arr1
        abs_diff = np.abs(diff)

        cells_changed = np.count_nonzero(diff)
        cells_increased = np.sum(diff > 0)
        cells_decreased = np.sum(diff < 0)

        # Calculate stats
        max_abs_diff = float(np.max(abs_diff)) if abs_diff.size > 0 else 0.0
        mean_abs_diff = float(np.mean(abs_diff)) if abs_diff.size > 0 else 0.0
        rmse = float(np.sqrt(np.mean(diff**2))) if diff.size > 0 else 0.0

        # Identify significant cell changes (top 10 largest differences)
        flat_indices = np.argsort(abs_diff, axis=None)[-10:][::-1]
        rows, cols = np.unravel_index(flat_indices, abs_diff.shape)

        cell_changes = []
        for r, c in zip(rows, cols):
            change_val = diff[r, c]
            if change_val != 0:
                cell_changes.append(
                    {
                        "i": int(r),
                        "j": int(c),
                        "old": float(arr1[r, c]),
                        "new": float(arr2[r, c]),
                        "change": float(change_val),
                    }
                )

        # Helper for handling zero-division
        def safe_div(n, d):
            return (n / d * 100.0) if d != 0 else 0.0

        mean_arr1 = float(np.mean(arr1)) if arr1.size > 0 else 0.0
        percent_rmse = safe_div(rmse, mean_arr1)

        return {
            "matrix_1": {"id": m1.id, "type": m1.matrix_type, "total": m1.total_trips},
            "matrix_2": {"id": m2.id, "type": m2.matrix_type, "total": m2.total_trips},
            "differences": {
                "max_abs_diff": max_abs_diff,
                "mean_abs_diff": mean_abs_diff,
                "rmse": rmse,
                "percent_rmse_m1": percent_rmse,
                "cells_changed": int(cells_changed),
                "cells_increased": int(cells_increased),
                "cells_decreased": int(cells_decreased),
            },
            "total_changes": int(cells_changed),
            "cell_changes": cell_changes,
        }

    def get_matrices_by_type(self, project_id: int, matrix_type: str) -> List[ODMatrix]:
        """Get all matrices of specific type for project."""
        return (
            self._session.query(ODMatrix)
            .filter(ODMatrix.project_id == project_id)
            .filter(ODMatrix.matrix_type == matrix_type)
            .order_by(ODMatrix.created_at.desc(), ODMatrix.id.desc())
            .all()
        )

    def get_latest_matrix(
        self, project_id: int, matrix_type: str = None
    ) -> Optional[ODMatrix]:
        """Get most recent matrix, optionally filtered by type."""
        query = self._session.query(ODMatrix).filter(ODMatrix.project_id == project_id)

        if matrix_type:
            query = query.filter(ODMatrix.matrix_type == matrix_type)

        return query.order_by(ODMatrix.created_at.desc(), ODMatrix.id.desc()).first()

    def get_matrix_evolution(self, project_id: int) -> List[dict]:
        """
        Get chronological sequence of matrices showing evolution.
        Uses deferred loading to avoid fetching heavy matrix_data blobb.
        """
        matrices = (
            self._session.query(ODMatrix)
            .filter(ODMatrix.project_id == project_id)
            .options(defer(ODMatrix.matrix_data))
            .order_by(ODMatrix.created_at.asc())
            .all()
        )

        evolution = []
        for m in matrices:
            evolution.append(
                {
                    "id": m.id,
                    "timestamp": m.created_at,
                    "matrix_type": m.matrix_type,
                    "method_used": m.method_used,
                    "total_trips": m.total_trips,
                    "parameters": m.parameters,
                }
            )
        return evolution
