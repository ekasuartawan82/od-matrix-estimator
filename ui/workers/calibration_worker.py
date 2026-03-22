"""
Calibration Worker Thread
==========================

Runs calibration in background thread to keep UI responsive.
"""

import logging
from PyQt6.QtCore import QThread, pyqtSignal
from od_matrix_app.services.calibration_service import CalibrationService
from od_matrix_app.services.calibration_result import CalibrationResult

logger = logging.getLogger(__name__)


class CalibrationWorker(QThread):
    """
    Background thread for running calibration.

    Signals:
        progress_update(current, total, message): Progress feedback
        result_ready(CalibrationResult): Calibration completed
        error_occurred(error_message): Error during calibration
    """

    # Signals (emitted from worker thread, received in main thread)
    progress_update = pyqtSignal(int, int, str)  # current, total, message
    result_ready = pyqtSignal(object)  # CalibrationResult
    error_occurred = pyqtSignal(str)  # error message

    def __init__(
        self,
        project_id: int,
        impedance_function: str,
        parameter_min: float,
        parameter_max: float,
        parameter_step: float,
        cost_measure: str = "time",
    ):
        """
        Initialize worker.
        """
        super().__init__()
        self.project_id = project_id
        self.impedance_function = impedance_function
        self.parameter_min = parameter_min
        self.parameter_max = parameter_max
        self.parameter_step = parameter_step
        self.cost_measure = cost_measure

        # Instantiate service here or pass in?
        # Better to instantiate here to be self-contained in thread context if needed,
        # though Service itself is synchronous.
        self.service = CalibrationService()
        self._is_cancelled = False

    def run(self):
        """
        Main worker method (runs in background thread).
        """
        logger.info(f"Calibration worker started for project {self.project_id}")

        try:
            result = self.service.run_calibration(
                project_id=self.project_id,
                impedance_function=self.impedance_function,
                parameter_min=self.parameter_min,
                parameter_max=self.parameter_max,
                parameter_step=self.parameter_step,
                cost_measure=self.cost_measure,
                progress_callback=self._handle_progress,
            )

            if not self._is_cancelled:
                self.result_ready.emit(result)
                logger.info("Calibration worker completed successfully")
            else:
                logger.info("Calibration worker cancelled")

        except InterruptedError:
            logger.info("Calibration worker interrupted cleanly.")
        except Exception as e:
            logger.error(f"Calibration worker error: {e}", exc_info=True)
            self.error_occurred.emit(str(e))

    def _handle_progress(self, current: int, total: int, message: str):
        """
        Handle progress callback from service.
        """
        if self._is_cancelled:
            raise InterruptedError("Calibration cancelled by user")

        self.progress_update.emit(current, total, message)

    def cancel(self):
        """
        Request cancellation.
        Called from main thread.
        """
        logger.info("Calibration cancellation requested")
        self._is_cancelled = True
