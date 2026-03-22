
import logging
from typing import Optional, Callable
from PyQt6.QtCore import QThread, pyqtSignal, QObject
from sqlalchemy.exc import OperationalError, IntegrityError, DBAPIError

from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.forecasting.forecasting_service import ForecastingService
from od_matrix_app.forecasting.types import ForecastResult
from od_matrix_app.forecasting.exceptions import ForecastingError

logger = logging.getLogger(__name__)

class OperationCancelledError(Exception):
    """Raised when the operation is cancelled by the user."""
    pass

class ForecastWorker(QThread):
    """
    Worker thread to execute forecasting tasks in the background.

    Thread Safety Model:
    - Creates independent UnitOfWork instances for thread safety.
    - Uses Double-Transaction Pattern:
      1. Lock Transaction: Atomically set status to 'running'.
      2. Work Transaction: Execute forecast, persist results, commit.
    """
    
    # Signals
    progress_updated = pyqtSignal(str, float)
    finished = pyqtSignal(object)             # ForecastResult (Primitives Only)
    error = pyqtSignal(Exception)
    cancelled = pyqtSignal()

    def __init__(self, scenario_id: int):
        super().__init__()
        self.scenario_id = scenario_id
        self._is_cancelled = False
        
    def run(self):
        """
        Execute forecast with proper transaction management.
        """
        scenario_id_for_handlers = self.scenario_id
        
        try:
            # --- TRANSACTION 1: ATOMIC LOCK ---
            with UnitOfWork() as lock_uow:
                if not lock_uow.forecast_scenarios.try_lock_for_execution(self.scenario_id):
                    lock_uow.rollback()
                    logger.warning(f"Scenario {self.scenario_id} is already locked.")
                    self.error.emit(Exception("Scenario is already running (locked)."))
                    return
                # Commit the lock so other threads can see it immediately
                lock_uow.commit() 
            
            # --- TRANSACTION 2: EXECUTION ---
            with UnitOfWork() as work_uow:
                service = ForecastingService(work_uow)
                
                if self._is_cancelled:
                    # Update status back to draft if cancelled here
                    # We can do it within this transaction or handle in catch
                    raise OperationCancelledError("Cancelled before start")

                # Checks cancellation inside via callback too
                result = service.run_forecast(
                    self.scenario_id,
                    progress_callback=self._progress_bridge
                )
                
                if self._is_cancelled:
                    raise OperationCancelledError("Cancelled during execution")
                
                # Update status to completed
                work_uow.forecast_scenarios.mark_completed(self.scenario_id)

                # CRITICAL: Commit BEFORE emitting results
                work_uow.commit()
                
                # Verify result is primitive DTO? (Implicit via types.py contract)
                self.finished.emit(result)

        except OperationCancelledError:
            self._handle_cancellation()
            
        except ValueError as e:
            self._handle_validation_error(scenario_id_for_handlers, str(e))
            
        except (OperationalError, DBAPIError) as e:
            self._handle_db_error(scenario_id_for_handlers, str(e))
            
        except IntegrityError as e:
            self._handle_integrity_error(scenario_id_for_handlers, str(e))
            
        except Exception as e:
            self._handle_unknown_error(scenario_id_for_handlers, str(e))

    def cancel(self):
        """Request cancellation of the worker."""
        self._is_cancelled = True

    def _progress_bridge(self, msg: str, pct: float):
        """Bridge between Service callback and Qt Signal."""
        if self._is_cancelled:
            raise OperationCancelledError("Forecast cancelled by user.")
        self.progress_updated.emit(msg, pct)

    # --- ERROR HANDLERS ---
    
    def _handle_cancellation(self):
        """Handle cleanup on cancel."""
        logger.info(f"Forecast {self.scenario_id} cancelled.")
        self._revert_status(self.scenario_id, 'draft')
        self.cancelled.emit()

    def _handle_validation_error(self, scenario_id, msg):
        """Handle expected validation errors."""
        logger.warning(f"Validation error for {scenario_id}: {msg}", exc_info=True)
        self._revert_status(scenario_id, 'draft')
        self.error.emit(ValueError(msg))

    def _handle_db_error(self, scenario_id, msg):
        """Handle database operational errors."""
        logger.error(f"Database error for {scenario_id}: {msg}", exc_info=True)
        self._revert_status(scenario_id, 'error')
        self.error.emit(Exception(f"Database Error: {msg}"))

    def _handle_integrity_error(self, scenario_id, msg):
        """Handle data integrity errors."""
        logger.error(f"Integrity error for {scenario_id}: {msg}", exc_info=True)
        self._revert_status(scenario_id, 'error')
        self.error.emit(Exception(f"Data Integrity Error: {msg}"))

    def _handle_unknown_error(self, scenario_id, msg):
        """Handle unexpected crashes."""
        logger.error(f"Critical error for {scenario_id}: {msg}", exc_info=True)
        self._revert_status(scenario_id, 'error')
        self.error.emit(Exception(f"System Error: {msg}"))
        
    def _revert_status(self, scenario_id, status):
        """Helper to revert status safely."""
        try:
             with UnitOfWork() as uow:
                 uow.forecast_scenarios.update_status(scenario_id, status)
                 uow.commit() # Ensure revert is saved
        except Exception:
             logger.error("Failed to revert status", exc_info=True)
