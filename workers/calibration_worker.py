"""
Calibration Worker Thread
==========================

Background thread for running calibration without blocking UI.
"""

from PyQt6.QtCore import QThread, pyqtSignal
from od_matrix_app.services.calibration_service import CalibrationService
import traceback
import logging

logger = logging.getLogger(__name__)


class CalibrationWorker(QThread):
    """
    Background worker for gravity model calibration.
    
    Signals:
        progress: (current, total, beta, rmse) - emitted after each parameter tested
        finished: (results_dict) - emitted when calibration complete
        error: (error_message) - emitted if error occurs
    """
    
    progress = pyqtSignal(int, int, float, float)  # current, total, beta, rmse
    finished = pyqtSignal(dict)  # results
    error = pyqtSignal(str)  # error message
    
    def __init__(
        self,
        project_id: int,
        impedance_function: str,
        param_min: float,
        param_max: float,
        param_step: float
    ):
        super().__init__()
        
        self.project_id = project_id
        self.impedance_function = impedance_function
        self.param_min = param_min
        self.param_max = param_max
        self.param_step = param_step
        
        # Instantiate service (thread-safe usage assumption: service methods are stateless/local)
        self.service = CalibrationService()
        self._is_cancelled = False
    
    def run(self):
        """Execute calibration in background thread."""
        logger.info("Starting calibration worker")
        try:
            # Run calibration with progress callback
            results = self.service.run_calibration(
                project_id=self.project_id,
                impedance_function=self.impedance_function,
                param_min=self.param_min,
                param_max=self.param_max,
                param_step=self.param_step,
                progress_callback=self._on_progress
            )
            
            if not self._is_cancelled:
                logger.info("Calibration worker finished successfully")
                self.finished.emit(results)
            else:
                logger.info("Calibration worker cancelled")
                
        except Exception as e:
            error_msg = f"Calibration failed: {str(e)}\n\n{traceback.format_exc()}"
            logger.error(error_msg)
            self.error.emit(error_msg)
    
    def _on_progress(self, current: int, total: int, beta: float, rmse: float):
        """Progress callback from service layer."""
        if not self._is_cancelled:
            self.progress.emit(current, total, beta, rmse)
    
    def cancel(self):
        """Request cancellation of calibration."""
        logger.info("Cancelling calibration worker")
        self._is_cancelled = True
