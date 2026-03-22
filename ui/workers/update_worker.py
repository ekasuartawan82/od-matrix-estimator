"""
Update Worker
=============

Background worker thread for Maximum Entropy matrix updating.
"""

from PyQt6.QtCore import QThread, pyqtSignal
from typing import Dict, Any, Optional
import logging

from od_matrix_app.services.maximum_entropy_service import (
    MaximumEntropyService,
    IterationStats,
    OptimizationResult
)

logger = logging.getLogger(__name__)


class UpdateWorker(QThread):
    """Worker thread for running matrix update optimization."""

    progress_update = pyqtSignal(int, dict)  # iteration, metrics
    finished = pyqtSignal(object)  # OptimizationResult
    error = pyqtSignal(str)

    def __init__(
        self, project_id: int, prior_matrix_id: int, parameters: Dict[str, Any]
    ):
        super().__init__()
        self.project_id = project_id
        self.prior_matrix_id = prior_matrix_id
        self.parameters = parameters
        self.service = MaximumEntropyService()
        self._is_cancelled = False

    def run(self):
        """Execute optimization."""
        try:
            # Run update
            result = self.service.run_maximum_entropy(
                project_id=self.project_id,
                prior_matrix_id=self.prior_matrix_id,
                max_iterations=self.parameters.get("max_iterations", 100),
                convergence_threshold=self.parameters.get("convergence_threshold", 0.001),
                learning_rate=self.parameters.get("learning_rate", 0.1),
                progress_callback=self._on_progress_callback,
            )

            if not self._is_cancelled:
                self.finished.emit(result)

        except Exception as e:
            if not self._is_cancelled:
                logger.error(f"Update failed: {e}", exc_info=True)
                self.error.emit(str(e))

    def cancel(self):
        """Request cancellation."""
        self._is_cancelled = True
        # NOTE: Service does not support cancellation check inside loop yet!
        # Ideally, pass a cancellation check function to service.
        # For now, we just ignore the result.

    def _on_progress_callback(self, stats: IterationStats):
        """Callback for service progress."""
        if self._is_cancelled:
            # If service supports cancellation exception, raise it here
            return 
            
        metrics = {
            "rmse": stats.rmse,
            "geh_pass": stats.geh_pass_rate,
            "objective": stats.objective,
            "gradient_norm": stats.gradient_norm
        }
        self.progress_update.emit(stats.iteration, metrics)
