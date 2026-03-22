from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QLabel, 
                             QProgressBar, QPushButton, QTextEdit)
from PyQt6.QtCore import QThread, pyqtSignal
import time
from typing import Dict, Any

class CalibrationWorker(QThread):
    """Background worker for calibration."""
    
    progress_update = pyqtSignal(int, int, float, dict)  # current, total, beta, metrics
    finished = pyqtSignal(dict)  # results
    error = pyqtSignal(str)  # error message
    
    def __init__(self, project_id: int):
        super().__init__()
        self.project_id = project_id
        
    def run(self):
        """Execute calibration in background."""
        # Import inside thread to avoid circular issues or early init
        from od_matrix_app.services.calibration_service import CalibrationService
        
        service = CalibrationService()
        
        try:
            # Execute real calibration
            result = service.run_calibration(
                project_id=self.project_id,
                impedance_function='exponential',
                param_min=0.01,
                param_max=0.30,
                param_step=0.01,
                progress_callback=self._on_progress
            )
            
            self.finished.emit(result)
            
        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            self.error.emit(f"{str(e)}\n\n{tb}")
    
    def _on_progress(self, current, total, beta, metrics):
        """Called by calibration service for each iteration."""
        self.progress_update.emit(current, total, beta, metrics)


class CalibrationDialog(QDialog):
    """Dialog for running calibration with progress."""
    
    def __init__(self, project_id: int, parent=None):
        super().__init__(parent)
        self.project_id = project_id
        self.result = None
        
        self.setWindowTitle("Running Calibration")
        self.setModal(True)
        self.resize(500, 400)
        
        self._setup_ui()
        
        # Start calibration automatically
        # Delay slightly to allow dialog to render
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(100, self.start_calibration)
    
    def _setup_ui(self):
        layout = QVBoxLayout()
        
        self.status_label = QLabel("Initializing calibration...")
        layout.addWidget(self.status_label)
        
        self.progress_bar = QProgressBar()
        layout.addWidget(self.progress_bar)
        
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log)
        
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.reject)
        layout.addWidget(self.cancel_button)
        
        self.setLayout(layout)
    
    def start_calibration(self):
        """Start calibration worker thread."""
        self.log.append("Starting calibration process...")
        self.worker = CalibrationWorker(self.project_id)
        self.worker.progress_update.connect(self.on_progress)
        self.worker.finished.connect(self.on_finished)
        self.worker.error.connect(self.on_error)
        self.worker.start()
    
    def on_progress(self, current, total, beta, metrics):
        """Update progress UI."""
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)
        
        self.status_label.setText(
            f"Testing beta = {beta:.4f} ({current}/{total})"
        )
        
        # Format log line
        rmse = metrics.get('rmse', 0)
        r2 = metrics.get('r_squared', 0)
        geh = metrics.get('geh_pass_rate', 0)
        
        log_msg = (f"Iter {current}/{total}: "
                  f"Beta={beta:.4f}, "
                  f"RMSE={rmse:.1f}, "
                  f"R²={r2:.3f}, "
                  f"GEH={geh:.1f}%")
        
        self.log.append(log_msg)
        # Scroll to bottom
        sb = self.log.verticalScrollBar()
        sb.setValue(sb.maximum())
    
    def on_finished(self, result):
        """Calibration completed."""
        self.result = result
        
        self.status_label.setText("Calibration Complete!")
        self.cancel_button.setText("Close")
        self.cancel_button.clicked.disconnect()
        self.cancel_button.clicked.connect(self.accept)
        
        opt_mets = result['optimal_metrics']
        
        summary = (f"\n{'='*40}\n"
                  f"CALIBRATION RESULTS\n"
                  f"{'='*40}\n"
                  f"Optimal Beta: {result['optimal_beta']:.4f}\n"
                  f"RMSE: {opt_mets['rmse']:.2f}\n"
                  f"R²: {opt_mets['r_squared']:.4f}\n"
                  f"GEH Pass Rate: {opt_mets['geh_pass_rate']:.1f}%\n"
                  f"%RMSE: {opt_mets['pct_rmse']:.1f}%\n"
                  f"{'='*40}")
        
        self.log.append(summary)
        
        # Save to database
        self._save_results(result)
    
    def on_error(self, error_msg):
        """Calibration failed."""
        self.status_label.setText("Calibration Failed!")
        self.log.append(f"\nERROR: {error_msg}")
        self.cancel_button.setText("Close")
        
    def _save_results(self, result):
        """Persist calibration results to database."""
        try:
            from od_matrix_app.services.calibration_service import CalibrationService
            service = CalibrationService()
            service.save_calibration(self.project_id, result)
            
            # Also save Optimal OD Matrix as 'calibrated' matrix
            # Note: save_calibration saves History. 
            # We want to save the OD Matrix explicitly too.
            # Updated: CalibrationService logic handles History.
            # Let's verify how to save the actual OD Matrix object.
            
            from od_matrix_app.repositories.unit_of_work import UnitOfWork
            from od_matrix_app.database.models import ODMatrix
            import json
            
            with UnitOfWork() as uow:
                 # Check if exists
                 existing = uow.od_matrices.get_by_project(self.project_id)
                 calib_mat = next((m for m in existing if m.matrix_type == 'calibrated'), None)
                 
                 import numpy as np
                 matrix_data = result['optimal_od_matrix']
                 
                 # Prepare meta
                 meta = {
                     'beta': result['optimal_beta'],
                     'metrics': result['optimal_metrics']
                 }
                 
                 if calib_mat:
                     calib_mat.set_matrix_from_numpy(matrix_data)
                     calib_mat.parameters = meta
                     calib_mat.method_used = 'gravity_exponential_real'
                     uow.od_matrices.update(calib_mat)
                 else:
                     new_mat = ODMatrix(
                         project_id=self.project_id,
                         matrix_type='calibrated',
                         method_used='gravity_exponential_real',
                         parameters=meta
                     )
                     new_mat.set_matrix_from_numpy(matrix_data)
                     uow.od_matrices.add(new_mat)
                     
                 uow.commit()
            
            self.log.append("\nResults saved to database.")
            
        except Exception as e:
            self.log.append(f"\nError saving results: {e}")
