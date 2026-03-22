"""
Update Selection Widget
=======================

Widget for selecting prior OD Matrix and validating traffic counts.
"""

from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QComboBox,
    QLabel,
    QHBoxLayout,
    QGroupBox,
    QFrame,
    QPushButton,
    QMessageBox
)
from od_matrix_app.services.assignment_service import AssignmentService
from od_matrix_app.services.project_service import ProjectService
import logging

logger = logging.getLogger(__name__)


class UpdateSelectionWidget(QWidget):
    """Widget to select prior matrix and show input status."""

    def __init__(self, project_id: int, parent=None):
        super().__init__(parent)
        self.project_id = project_id
        self.service = AssignmentService()
        self.project_service = ProjectService()
        self._init_ui()
        self._load_data()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        group = QGroupBox("1. Input Selection")
        group_layout = QVBoxLayout()

        # Matrix Selection
        matrix_layout = QHBoxLayout()
        matrix_layout.addWidget(QLabel("Prior Matrix:"))
        self.combo_matrix = QComboBox()
        self.combo_matrix.setMinimumWidth(250)
        matrix_layout.addWidget(self.combo_matrix)
        
        # New Button for Auto-Fix
        self.btn_create_seed = QPushButton("Generate Seed Matrix")
        self.btn_create_seed.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        self.btn_create_seed.setToolTip("Create a flat 'Unity' matrix if no prior matrix exists.")
        self.btn_create_seed.clicked.connect(self._create_seed_matrix)
        self.btn_create_seed.hide() # Hidden by default
        matrix_layout.addWidget(self.btn_create_seed)
        
        # New Button for Uniform Prior (Advanced)
        self.btn_create_uniform = QPushButton("Create Uniform Prior")
        self.btn_create_uniform.setToolTip("Create a uniform distribution matrix with specific total trips.")
        self.btn_create_uniform.clicked.connect(self._create_uniform_prior)
        matrix_layout.addWidget(self.btn_create_uniform)
        
        group_layout.addLayout(matrix_layout)

        # Traffic Counts Status
        self.lbl_counts_status = QLabel("Checking traffic counts...")
        self.lbl_counts_status.setStyleSheet("color: gray;")
        group_layout.addWidget(self.lbl_counts_status)

        group.setLayout(group_layout)
        layout.addWidget(group)

    def _load_data(self):
        """Load available matrices and check counts."""
        try:
            # Load Matrices
            matrices = self.service.get_available_matrices(self.project_id)
            self.combo_matrix.clear()
            for m in matrices:
                # Add extra info to name
                name = m["name"]
                if m.get('method_used') == 'uniform_distribution':
                    name = f"[UNIFORM] {name}"
                self.combo_matrix.addItem(name, m["id"])

            if not matrices:
                self.combo_matrix.setPlaceholderText("No OD Matrices available")
                self.combo_matrix.setEnabled(False)
                self.btn_create_seed.show()
                self.lbl_counts_status.setText("⚠ Missing Prior Matrix. Click 'Generate Seed Matrix'.")
                self.lbl_counts_status.setStyleSheet("color: orange;")
            else:
                self.combo_matrix.setEnabled(True)
                self.btn_create_seed.hide()
                self.lbl_counts_status.setText("✓ Traffic counts loaded")
                self.lbl_counts_status.setStyleSheet("color: green;")

        except Exception as e:
            logger.error(f"Failed to load selection data: {e}")
            self.lbl_counts_status.setText("⚠ Failed to load inputs")
            self.lbl_counts_status.setStyleSheet("color: red;")
            
    def _create_seed_matrix(self):
        """Create a seed matrix automatically."""
        try:
            mid = self.project_service.create_unity_seed_matrix(self.project_id)
            if mid:
                QMessageBox.information(self, "Success", "Seed Matrix (Unity) created successfully.")
                self._load_data() # Reload
                
                # Auto-select the new matrix
                index = self.combo_matrix.findData(mid)
                if index >= 0:
                    self.combo_matrix.setCurrentIndex(index)
            else:
                QMessageBox.warning(self, "Failed", "Could not create seed matrix (No zones?).")
                
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to create seed matrix: {e}")

    def _create_uniform_prior(self):
        """Create a uniform prior matrix."""
        from PyQt6.QtWidgets import QInputDialog
        try:
            total, ok = QInputDialog.getDouble(
                self, "Create Uniform Prior", 
                "Enter Total Trips Target:", 
                value=23837.0, min=1.0, max=10000000.0, decimals=1
            )
            if ok:
                mid = self.project_service.create_uniform_prior_matrix(self.project_id, total)
                if mid:
                    QMessageBox.information(self, "Success", f"Uniform Matrix (Total={total}) created.")
                    self._load_data()
                    index = self.combo_matrix.findData(mid)
                    if index >= 0:
                        self.combo_matrix.setCurrentIndex(index)
        except Exception as e:
             QMessageBox.critical(self, "Error", f"Failed: {e}")

    def get_selected_matrix_id(self):
        """Return selected matrix ID."""
        return self.combo_matrix.currentData()
