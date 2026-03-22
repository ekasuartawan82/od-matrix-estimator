"""
Assignment Tab
==============

Tab widget for running network assignment and viewing results.
"""

import logging
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QPushButton,
    QMessageBox,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from od_matrix_app.services.assignment_service import AssignmentService
from od_matrix_app.services.assignment_result import AssignmentResult
from od_matrix_app.ui.widgets.summary_statistics_widget import SummaryStatisticsWidget
from od_matrix_app.ui.widgets.assignment_results_table import AssignmentResultsTable

logger = logging.getLogger(__name__)


class AssignmentWorker(QThread):
    """Worker thread for running assignment."""

    finished = pyqtSignal(object)  # AssignmentResult
    error = pyqtSignal(str)

    def __init__(self, project_id, od_matrix_id):
        super().__init__()
        self.project_id = project_id
        self.od_matrix_id = od_matrix_id
        self.service = AssignmentService()

    def run(self):
        try:
            result = self.service.run_assignment(self.project_id, self.od_matrix_id)
            self.finished.emit(result)
        except Exception as e:
            logger.error(f"Assignment failed: {e}", exc_info=True)
            self.error.emit(str(e))


class AssignmentTab(QWidget):
    """Main tab for assignment workflow."""

    def __init__(self, project_id=None, parent=None):
        super().__init__(parent)
        self.project_id = project_id
        self.service = AssignmentService()
        self._init_ui()
        if self.project_id:
            self._load_matrices()

    def set_project(self, project_id: int):
        """Set project ID and reload."""
        self.project_id = project_id
        self._load_matrices()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # 1. Controls Area
        controls_layout = QHBoxLayout()

        controls_layout.addWidget(QLabel("Select OD Matrix:"))

        self.combo_matrix = QComboBox()
        self.combo_matrix.setMinimumWidth(250)
        controls_layout.addWidget(self.combo_matrix)

        self.btn_run = QPushButton("Run Assignment")
        self.btn_run.clicked.connect(self._on_run_assignment)
        controls_layout.addWidget(self.btn_run)

        controls_layout.addStretch()
        layout.addLayout(controls_layout)

        # 2. Summary Statistics
        self.summary_widget = SummaryStatisticsWidget()
        layout.addWidget(self.summary_widget)

        # 3. Results Table
        self.results_table = AssignmentResultsTable()
        layout.addWidget(self.results_table)

    def _load_matrices(self):
        """Load available OD matrices into combobox."""
        try:
            matrices = self.service.get_available_matrices(self.project_id)
            self.combo_matrix.clear()

            for m in matrices:
                self.combo_matrix.addItem(m["name"], m["id"])

            if not matrices:
                self.btn_run.setEnabled(False)
                self.combo_matrix.setPlaceholderText("No OD Matrices available")
            else:
                self.btn_run.setEnabled(True)

        except Exception as e:
            logger.error(f"Failed to load matrices: {e}")
            QMessageBox.warning(self, "Error", "Failed to load OD matrices.")

    def _on_run_assignment(self):
        """Handle run button click."""
        matrix_id = self.combo_matrix.currentData()
        if not matrix_id:
            return

        self.btn_run.setEnabled(False)
        self.combo_matrix.setEnabled(False)
        self.results_table.clear()
        self.summary_widget.clear()

        # Create worker
        self.worker = AssignmentWorker(self.project_id, matrix_id)
        self.worker.finished.connect(self._on_assignment_finished)
        self.worker.error.connect(self._on_assignment_error)
        self.worker.start()

    def _on_assignment_finished(self, result: AssignmentResult):
        """Handle successful assignment."""
        self.btn_run.setEnabled(True)
        self.combo_matrix.setEnabled(True)

        self.summary_widget.update_statistics(result)
        self.results_table.set_result(result)

    def _on_assignment_error(self, error_msg: str):
        """Handle error."""
        self.btn_run.setEnabled(True)
        self.combo_matrix.setEnabled(True)
        QMessageBox.critical(self, "Assignment Failed", error_msg)

    def refresh(self):
        """Refresh data (e.g. if new matrices created)."""
        self._load_matrices()
