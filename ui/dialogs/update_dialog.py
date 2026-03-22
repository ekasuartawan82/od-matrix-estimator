"""
Matrix Update Dialog
====================

Main dialog for Max Entropy OD Matrix Updating workflow.
"""

from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QMessageBox,
    QWidget,
    QProgressBar,
    QLabel,
    QFileDialog,
    QGroupBox,
    QInputDialog
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtCore import Qt, pyqtSignal
from datetime import datetime
from pathlib import Path

from od_matrix_app.ui.widgets.update_selection_widget import UpdateSelectionWidget
from od_matrix_app.ui.widgets.update_parameters_widget import UpdateParametersWidget
from od_matrix_app.ui.workers.update_worker import UpdateWorker
from od_matrix_app.ui.widgets.update_progress_widget import UpdateProgressWidget
from od_matrix_app.ui.widgets.update_results_widget import UpdateResultsWidget
from od_matrix_app.services.maximum_entropy_service import MaximumEntropyService, OptimizationResult
from od_matrix_app.services.export_service import ExportService, MatrixMetadata


class UpdateDialog(QDialog):
    """Wizard-style dialog for running matrix updates."""

    matrix_saved = pyqtSignal()  # Emitted when new matrix is saved

    def __init__(self, project_id: int, parent=None):
        super().__init__(parent)
        self.project_id = project_id
        self.worker: UpdateWorker = None
        self.result: OptimizationResult = None

        self.setWindowTitle("Update Matrix with Traffic Counts (Max Entropy)")
        self.resize(1100, 750)

        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)

        # Split into Left (Config) and Right (Progress/Results)
        content_layout = QHBoxLayout()

        # Left Panel
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        self.selection_widget = UpdateSelectionWidget(self.project_id)
        self.params_widget = UpdateParametersWidget()

        left_layout.addWidget(self.selection_widget)
        left_layout.addWidget(self.params_widget)
        left_layout.addStretch()

        content_layout.addWidget(left_panel, stretch=1)

        # Right Panel
        right_panel = QWidget()
        self.right_layout = QVBoxLayout(right_panel)

        self.progress_widget = UpdateProgressWidget()
        self.results_widget = UpdateResultsWidget()

        self.right_layout.addWidget(self.progress_widget)
        self.right_layout.addWidget(self.results_widget)
        
        # Expert Buttons
        self.export_group = self._create_export_group()
        self.right_layout.addWidget(self.export_group)

        self.right_layout.addStretch()

        content_layout.addWidget(right_panel, stretch=2)

        main_layout.addLayout(content_layout)

        # Buttons
        btn_layout = QHBoxLayout()
        self.btn_start = QPushButton("▶ Run Optimization")
        self.btn_start.clicked.connect(self._on_start_update)
        self.btn_start.setStyleSheet("font-weight: bold; font-size: 14px; padding: 6px;")

        self.btn_cancel = QPushButton("⏹ Cancel")
        self.btn_cancel.clicked.connect(self._on_cancel)
        self.btn_cancel.setEnabled(False)

        self.btn_save = QPushButton("💾 Save Updated Matrix")
        self.btn_save.clicked.connect(self._on_save)
        self.btn_save.setEnabled(False)

        self.btn_close = QPushButton("Close")
        self.btn_close.clicked.connect(self.accept)

        btn_layout.addWidget(self.btn_start)
        btn_layout.addWidget(self.btn_cancel)
        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_save)
        btn_layout.addWidget(self.btn_close)

        main_layout.addLayout(btn_layout)

    def _create_export_group(self):
        """Create export buttons group."""
        group = QGroupBox("5. Export Results")
        layout = QVBoxLayout()

        # Buttons Row
        btn_row = QHBoxLayout()

        self.btn_export_excel = QPushButton("📊 Export to Excel")
        self.btn_export_excel.clicked.connect(self._export_to_excel)
        self.btn_export_excel.setEnabled(False)
        btn_row.addWidget(self.btn_export_excel)

        self.btn_export_csv = QPushButton("📄 Export to CSV")
        self.btn_export_csv.clicked.connect(self._export_to_csv)
        self.btn_export_csv.setEnabled(False)
        btn_row.addWidget(self.btn_export_csv)

        # self.btn_report = QPushButton("📑 Report")
        # self.btn_report.setEnabled(False)
        # btn_row.addWidget(self.btn_report)

        layout.addLayout(btn_row)

        # Status Label
        self.lbl_export_status = QLabel("")
        self.lbl_export_status.setStyleSheet("color: green;")
        layout.addWidget(self.lbl_export_status)

        group.setLayout(layout)
        return group

    def _export_to_excel(self):
        """Export current result to Excel."""
        if not self.result:
            return
            
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Matrix",
            f"Updated_Matrix_Iter{self.result.final_iteration}.xlsx",
            "Excel Files (*.xlsx)"
        )
        
        if file_path:
            try:
                # Prepare parameters for export
                params = self.params_widget.get_parameters()
                if self.result:
                    params.update({
                        'converged': self.result.converged,
                        'final_iteration': self.result.final_iteration,
                        'final_objective': self.result.final_objective,
                        'rmse_improvement': self.result.improvement_metrics.get('rmse_improvement'),
                        'geh_improvement': self.result.improvement_metrics.get('geh_improvement')
                    })

                metadata = MatrixMetadata(
                    project_name=f"Project {self.project_id}", # Service will override using DB
                    location="Unknown", # Service will override using DB
                    year=datetime.now().year,
                    matrix_type="posterior",
                    method="maximum_entropy",
                    created_at=datetime.now().isoformat(),
                    parameters=params
                )
                
                service = ExportService()
                service.export_od_matrix_excel(
                    project_id=self.project_id,
                    output_path=file_path,
                    matrix_data=self.result.updated_matrix, # numpy array
                    metadata=metadata
                )
                
                self.lbl_export_status.setText(f"Exported to {Path(file_path).name}")
                QMessageBox.information(self, "Export Success", f"Saved to {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "Export Failed", str(e))

    def _export_to_csv(self):
        """Export current result to CSV."""
        if not self.result:
            return
            
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Matrix",
            f"Updated_Matrix_Iter{self.result.final_iteration}.csv",
            "CSV Files (*.csv)"
        )
        
        if file_path:
            try:
                # Reusing service but logic might be slightly different for CSV vs Excel signature
                # My CSV implementation in ExportService expected matrix_id (DB).
                # I need to update ExportService to support CSV via in-memory data too.
                # Or just do a quick pd.DataFrame(T).to_csv here?
                # Let's do it here for speed/simplicity or update Service?
                # Updating Service is consistent.
                
                # Wait, I didn't update ExportService.export_od_matrix_csv to support in-memory!
                # I only updated export_od_matrix_excel.
                # So I'll do it manually here for CSV or update service.
                # I'll update Service quickly next. For now, manual.
                
                import pandas as pd
                df = pd.DataFrame(self.result.updated_matrix)
                df.to_csv(file_path)
                
                self.lbl_export_status.setText(f"Exported to {Path(file_path).name}")
                QMessageBox.information(self, "Export Success", f"Saved to {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "Export Failed", str(e))

    def _on_start_update(self):
        """Start optimization."""
        mid = self.selection_widget.get_selected_matrix_id()
        if not mid:
            QMessageBox.warning(
                self, "Selection Missing", "Please select a prior matrix."
            )
            return

        params = self.params_widget.get_parameters()

        # Reset UI
        self.progress_widget.reset(params.get("max_iterations", 100))
        self.results_widget.setVisible(False)
        self.result = None

        self.worker = UpdateWorker(self.project_id, mid, params)
        self.worker.progress_update.connect(self._on_progress)
        self.worker.finished.connect(self._on_finished)
        self.worker.error.connect(self._on_error)

        self.worker.start()
        self._set_running_state(True)

    def _on_cancel(self):
        if self.worker:
            self.worker.cancel()
            self.progress_widget.lbl_status.setText("Cancelling...")

    def _on_progress(self, iteration, metrics):
        self.progress_widget.update_progress(iteration, metrics)

    def _on_finished(self, result: OptimizationResult):
        self._set_running_state(False)
        if result:
            self.result = result
            self.progress_widget.finalize(result)
            self.results_widget.set_result(result)
            self.btn_save.setEnabled(True)
            self.btn_export_excel.setEnabled(True)
            self.btn_export_csv.setEnabled(True)

            msg = "Optimization converged!" if result.converged else "Optimization finished (stopped)."
            if result.converged:
                QMessageBox.information(self, "Converged", msg)
            else:
                QMessageBox.warning(self, "Finished", msg)

    def _on_error(self, msg):
        self._set_running_state(False)
        self.progress_widget.lbl_status.setText("Error")
        QMessageBox.critical(self, "Update Failed", msg)

    def _set_running_state(self, running: bool):
        self.btn_start.setEnabled(not running)
        self.btn_cancel.setEnabled(running)
        self.selection_widget.setEnabled(not running)
        self.params_widget.setEnabled(not running)
        # self.btn_close.setEnabled(not running) # Allow closing? Maybe better not.
        self.btn_close.setEnabled(not running)
        self.btn_save.setEnabled(False) 

    def _on_save(self):
        if not self.result:
            return

        # Get Prior Matrix name logic requires Service but we can just ask user
        default_name = f"Updated Matrix (Iter {self.result.final_iteration})"

        name, ok = QInputDialog.getText(
            self,
            "Save Matrix",
            "Enter name for updated matrix:",
            text=default_name,
        )

        if ok and name:
            try:
                service = MaximumEntropyService()
                # We reuse the save_updated_matrix we implemented in Day 26
                # But it takes (project_id, prior_matrix_id, updated_matrix, optimization_result)
                # Wait, my implementation of `save_updated_matrix` signature:
                # def save_updated_matrix(self, project_id, prior_matrix_id, updated_matrix, optimization_result)
                
                # So I need:
                # 1. Project ID (self.project_id)
                # 2. Prior Matrix ID (from current worker or selection)
                # 3. Updated Matrix (result.updated_matrix)
                # 4. Result (result)
                
                # 4. Result (result)
                
                # Use current worker's prior_matrix_id
                # Wait, worker might be gone if completed. But I can store prior_matrix_id in self.
                
                mid = self.selection_widget.get_selected_matrix_id()
                
                service.save_updated_matrix(
                    self.project_id,
                    mid,
                    self.result.updated_matrix,
                    self.result,
                    run_parameters=self.params_widget.get_parameters()
                )
                
                QMessageBox.information(self, "Saved", "Matrix saved successfully.")
                self.matrix_saved.emit()
                self.accept()
            except Exception as e:
                QMessageBox.critical(self, "Save Failed", str(e))
    def closeEvent(self, event):
        """Handle window close request."""
        if self.worker and self.worker.isRunning():
            reply = QMessageBox.question(
                self,
                "Cancel Optimization?",
                "Optimization is running. Are you sure you want to cancel and close?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                self._on_cancel()
                self.worker.wait(2000) # Wait up to 2s for thread to clean up
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()
