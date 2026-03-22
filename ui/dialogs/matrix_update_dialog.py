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
)
from PyQt6.QtCore import Qt, pyqtSignal

from od_matrix_app.ui.widgets.update_selection_widget import UpdateSelectionWidget
from od_matrix_app.ui.widgets.update_parameters_widget import UpdateParametersWidget
from od_matrix_app.ui.workers.update_worker import UpdateWorker
from od_matrix_app.ui.widgets.update_progress_widget import UpdateProgressWidget
from od_matrix_app.ui.widgets.update_results_widget import UpdateResultsWidget
from od_matrix_app.services.update_service import UpdateService
from od_matrix_app.services.update_result import UpdateResult
from PyQt6.QtWidgets import QInputDialog


class MatrixUpdateDialog(QDialog):
    """Wizard-style dialog for running matrix updates."""

    matrix_saved = pyqtSignal()  # Emitted when new matrix is saved

    def __init__(self, project_id: int, parent=None):
        super().__init__(parent)
        self.project_id = project_id
        self.worker = None
        self.result = None

        self.setWindowTitle("Update Matrix with Traffic Counts (Max Entropy)")
        self.resize(1000, 700)  # Wider for chart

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
        self.right_layout.addStretch()

        content_layout.addWidget(right_panel, stretch=2)

        main_layout.addLayout(content_layout)

        # Buttons
        btn_layout = QHBoxLayout()
        self.btn_start = QPushButton("▶ Start Update")
        self.btn_start.clicked.connect(self._on_start_update)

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
        self.progress_widget.reset(params["max_iterations"])
        self.results_widget.setVisible(False)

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

    def _on_finished(self, result: UpdateResult):
        self._set_running_state(False)
        if result:
            self.result = result
            self.progress_widget.finalize(result)
            self.results_widget.set_result(result)
            self.btn_save.setEnabled(True)

            msg = f"Update complete. Reason: {result.convergence_reason}"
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
        self.btn_close.setEnabled(not running)
        self.btn_save.setEnabled(False)  # Disable save while running

    def _on_save(self):
        if not self.result:
            return

        name, ok = QInputDialog.getText(
            self,
            "Save Matrix",
            "Enter name for updated matrix:",
            text=f"{self.result.prior_matrix_name} (Updated)",
        )

        if ok and name:
            try:
                service = UpdateService()
                new_id = service.save_updated_matrix(self.project_id, self.result, name)
                QMessageBox.information(self, "Saved", "Matrix saved successfully.")
                self.matrix_saved.emit()
                self.accept()
            except Exception as e:
                QMessageBox.critical(self, "Save Failed", str(e))
