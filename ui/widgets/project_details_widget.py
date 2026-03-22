"""
Project Details Widget
======================

Displays detailed project information in tabbed interface.
"""

import logging
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QTabWidget,
    QTableView,
    QFormLayout,
    QGroupBox,
    QMessageBox,
    QHeaderView,
)
from PyQt6.QtCore import pyqtSignal, Qt
from od_matrix_app.services.project_service import ProjectService
from od_matrix_app.services.zone_service import ZoneService
from od_matrix_app.ui.models.zone_table_model import ZoneTableModel
from od_matrix_app.ui.models.zone_table_model import ZoneTableModel
from od_matrix_app.ui.widgets.assignment_tab import AssignmentTab
from od_matrix_app.ui.widgets.network_table import NetworkTableWidget
from od_matrix_app.ui.dialogs.link_details_dialog import LinkDetailsDialog
from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.services.forensic_service import ForensicService
from PyQt6.QtWidgets import QFileDialog

logger = logging.getLogger(__name__)


class ProjectDetailsWidget(QWidget):
    # ... (skipping docstring)

    # Signals
    back_requested = pyqtSignal()  # Emitted when user wants to go back to list

    def __init__(self):
        super().__init__()
        self.project_service = ProjectService()
        self.zone_service = ZoneService()
        self.forensic_service = ForensicService()
        self.current_project_id = None
        self._setup_ui()

    def _setup_ui(self):
        """Setup user interface."""
        layout = QVBoxLayout()

        # Header with back button
        header_layout = QHBoxLayout()

        self.back_button = QPushButton("← Back to List")
        self.back_button.clicked.connect(self.back_requested.emit)
        header_layout.addWidget(self.back_button)

        self.project_name_label = QLabel()
        self.project_name_label.setStyleSheet("font-size: 18px; font-weight: bold;")
        header_layout.addWidget(self.project_name_label)

        header_layout.addStretch()

        # Edit button
        self.edit_button = QPushButton("Edit Project")
        self.edit_button.clicked.connect(self._on_edit_clicked)
        header_layout.addWidget(self.edit_button)

        # Forensic Button
        self.forensic_button = QPushButton("🛡 Forensic Snapshot")
        self.forensic_button.clicked.connect(self._on_forensic_clicked)
        header_layout.addWidget(self.forensic_button)

        layout.addLayout(header_layout)

        # Tab widget
        self.tab_widget = QTabWidget()

        # Create tabs
        self.info_tab = self._create_info_tab()
        self.zones_tab = self._create_zones_tab()
        self.od_matrices_tab = self._create_od_matrices_tab()
        self.network_tab = self._create_network_tab()
        self.assignment_tab = AssignmentTab()  # Initialize with None
        self.calibration_tab = self._create_calibration_tab()
        self.validation_tab = self._create_validation_tab()

        # Add tabs (some will be added dynamically based on data)
        self.tab_widget.addTab(self.info_tab, "Project Info")
        self.tab_widget.addTab(self.od_matrices_tab, "OD Matrices")
        self.tab_widget.addTab(self.zones_tab, "Zones")
        self.tab_widget.addTab(self.network_tab, "Network")
        self.tab_widget.addTab(self.assignment_tab, "Assignment")

        layout.addWidget(self.tab_widget)

        self.setLayout(layout)

    def _create_info_tab(self):
        widget = QWidget()
        layout = QFormLayout(widget)
        self.location_label = QLabel()
        self.year_label = QLabel()
        self.type_label = QLabel()
        self.status_label = QLabel()
        self.created_label = QLabel()
        self.modified_label = QLabel()

        self.zone_count_label = QLabel()
        self.production_total_label = QLabel()
        self.attraction_total_label = QLabel()
        self.balance_label = QLabel()

        layout.addRow("Location:", self.location_label)
        layout.addRow("Year:", self.year_label)
        layout.addRow("Type:", self.type_label)
        layout.addRow("Status:", self.status_label)
        layout.addRow("Created:", self.created_label)
        layout.addRow("Modified:", self.modified_label)
        layout.addRow("Zone Count:", self.zone_count_label)
        layout.addRow("Total Production:", self.production_total_label)
        layout.addRow("Total Attraction:", self.attraction_total_label)
        layout.addRow("Balance:", self.balance_label)

        return widget

    def _create_zones_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        self.zones_table = QTableView()
        self.zones_model = ZoneTableModel()
        self.zones_table.setModel(self.zones_model)
        layout.addWidget(self.zones_table)
        return widget

    def _create_network_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        # Summary Group
        summary_group = QGroupBox("Network Summary")
        summary_layout = QFormLayout()
        
        self.network_status_label = QLabel()
        self.node_count_label = QLabel()
        self.centroid_count_label = QLabel()
        self.link_count_label = QLabel()
        self.total_length_label = QLabel()

        summary_layout.addRow("Status:", self.network_status_label)
        summary_layout.addRow("Nodes:", self.node_count_label)
        summary_layout.addRow("Centroids:", self.centroid_count_label)
        summary_layout.addRow("Links:", self.link_count_label)
        summary_layout.addRow("Length:", self.total_length_label)
        
        summary_group.setLayout(summary_layout)
        layout.addWidget(summary_group)
        
        # Network Table
        self.network_table = NetworkTableWidget()
        self.network_table.link_edit_requested.connect(self._open_link_dialog)
        layout.addWidget(self.network_table)
        
        return widget

    def _create_calibration_tab(self):
        widget = QWidget()
        layout = QFormLayout(widget)
        self.cal_function_label = QLabel()
        self.cal_parameter_label = QLabel()
        self.cal_rmse_label = QLabel()
        self.cal_r2_label = QLabel()
        self.cal_date_label = QLabel()

        layout.addRow("Function:", self.cal_function_label)
        layout.addRow("Parameter:", self.cal_parameter_label)
        layout.addRow("RMSE:", self.cal_rmse_label)
        layout.addRow("R2:", self.cal_r2_label)
        layout.addRow("Date:", self.cal_date_label)
        return widget

    def _create_validation_tab(self):
        widget = QWidget()
        layout = QFormLayout(widget)
        self.val_matrix_count_label = QLabel()
        self.val_best_tier_label = QLabel()

        layout.addRow("Validated Matrices:", self.val_matrix_count_label)
        layout.addRow("Best Quality Tier:", self.val_best_tier_label)
        return widget

    def load_project(self, project_id: int):
        """
        Load and display project details.

        Args:
            project_id: Project ID to load
        """
        logger.info(f"Loading project details for ID: {project_id}")
        self.current_project_id = project_id

        try:
            # Load project summary
            project = self.project_service.get_project(project_id)
            if not project:
                QMessageBox.warning(
                    self,
                    "Project Not Found",
                    f"Project with ID {project_id} not found.",
                )
                return

            # Update header
            self.project_name_label.setText(project.name)

            # Load data for each tab
            self._load_info_tab(project)
            self._load_zones_tab(project_id)
            self._load_od_matrices_tab(project_id)
            self._load_network_tab(project_id)

            # Update assignment tab
            self.assignment_tab.set_project(project_id)

            # Load optional tabs
            self._load_calibration_tab(project_id)
            self._load_validation_tab(project_id)

        except Exception as e:
            logger.error(f"Error loading project details: {e}", exc_info=True)
            QMessageBox.critical(
                self, "Error", f"Failed to load project details: {str(e)}"
            )

    def _load_info_tab(self, project):
        """Load project info tab data."""
        self.location_label.setText(project.location)
        self.year_label.setText(str(project.analysis_year))
        self.type_label.setText(project.project_type or "Not specified")
        self.status_label.setText(project.status.capitalize())
        self.created_label.setText(project.created_at.strftime("%Y-%m-%d %H:%M"))
        self.modified_label.setText(project.modified_at.strftime("%Y-%m-%d %H:%M"))

        # Load zone statistics
        stats = self.zone_service.get_zone_statistics(project.id)
        self.zone_count_label.setText(str(stats["zone_count"]))
        self.production_total_label.setText(f"{stats['total_production']:.0f} trips")
        self.attraction_total_label.setText(f"{stats['total_attraction']:.0f} trips")

        if stats["balanced"]:
            self.balance_label.setText("✓ Balanced")
            self.balance_label.setStyleSheet("color: green;")
        else:
            imbalance = stats["imbalance"]
            self.balance_label.setText(f"⚠ Imbalance: {imbalance:.0f} trips")
            self.balance_label.setStyleSheet("color: orange;")

    def _load_zones_tab(self, project_id: int):
        """Load zones tab data."""
        zones = self.zone_service.get_zones_for_project(project_id)
        self.zones_model.update_zones(zones)

        # Auto-size columns
        self.zones_table.resizeColumnsToContents()

    def _load_network_tab(self, project_id: int):
        """Load network tab data."""
        summary = self.project_service.get_network_summary(project_id)

        if summary["has_network"]:
            self.network_status_label.setText("✓ Network defined")
            self.network_status_label.setStyleSheet("color: green;")
            self.node_count_label.setText(str(summary["node_count"]))
            self.centroid_count_label.setText(str(summary["centroid_count"]))
            self.link_count_label.setText(str(summary["link_count"]))
            self.total_length_label.setText(
                f"{summary['total_network_length_km']:.2f} km"
            )
            
            # Load links table
            links = self.project_service.get_network_links(project_id)
            self.network_table.load_links(links)
            
        else:
            self.network_status_label.setText("✗ No network defined")
            self.network_status_label.setStyleSheet("color: red;")
            self.node_count_label.setText("0")
            self.centroid_count_label.setText("0")
            self.link_count_label.setText("0")
            self.total_length_label.setText("0.00 km")
            self.network_table.setRowCount(0)

    def _open_link_dialog(self, link_id: int):
        """Open dialog to edit link details."""
        if not self.current_project_id:
            return
            
        try:
            # We open a new UoW for the edit session
            with UnitOfWork() as uow:
                dialog = LinkDetailsDialog(self.current_project_id, link_id, uow, self)
                if dialog.exec():
                    # Refresh tab on save
                    self._load_network_tab(self.current_project_id)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not open link details: {e}")

    def _load_calibration_tab(self, project_id: int):
        """Load calibration tab data."""
        status = self.project_service.get_calibration_status(project_id)

        if status["has_calibration"]:
            # Show tab if hidden
            if self.tab_widget.indexOf(self.calibration_tab) == -1:
                self.tab_widget.addTab(self.calibration_tab, "Calibration")

            # Populate data
            self.cal_function_label.setText(status["latest_function"])
            self.cal_parameter_label.setText(f"{status['latest_parameter']:.4f}")
            self.cal_rmse_label.setText(f"{status['latest_rmse']:.2f}")
            self.cal_r2_label.setText(f"{status['latest_r2']:.4f}")
            self.cal_date_label.setText(
                status["latest_date"].strftime("%Y-%m-%d %H:%M")
            )
        else:
            # Remove tab if present
            index = self.tab_widget.indexOf(self.calibration_tab)
            if index != -1:
                self.tab_widget.removeTab(index)

    def _load_validation_tab(self, project_id: int):
        """Load validation tab data."""
        status = self.project_service.get_validation_status(project_id)

        if status["has_validation"]:
            # Show tab if hidden
            if self.tab_widget.indexOf(self.validation_tab) == -1:
                self.tab_widget.addTab(self.validation_tab, "Validation")

            # Populate data
            self.val_matrix_count_label.setText(str(status["validated_matrices"]))

            tier = status["best_quality_tier"]
            tier_text = f"Tier {tier}" if tier else "Not assessed"
            self.val_best_tier_label.setText(tier_text)
        else:
            # Remove tab if present
            index = self.tab_widget.indexOf(self.validation_tab)
            if index != -1:
                self.tab_widget.removeTab(index)

    def _create_od_matrices_tab(self):
        """Create OD matrices tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Action Bar
        action_layout = QHBoxLayout()
        self.btn_update_matrix = QPushButton(
            "📈 Update Matrix with Counts (Max Entropy)"
        )
        self.btn_update_matrix.clicked.connect(self._on_update_matrix)
        action_layout.addWidget(self.btn_update_matrix)
        action_layout.addStretch()
        layout.addLayout(action_layout)

        # Table
        self.matrices_table = QTableView()
        # Note: We'll set model in load_project/load_tab
        layout.addWidget(self.matrices_table)

        return widget

    def _load_od_matrices_tab(self, project_id: int):
        """Load OD matrices tab data."""
        from PyQt6.QtGui import QStandardItemModel, QStandardItem

        matrices = self.project_service.get_od_matrices(project_id)

        model = QStandardItemModel(len(matrices), 4)
        model.setHorizontalHeaderLabels(["ID", "Name", "Type", "Description"])

        for row, matrix in enumerate(matrices):
            model.setItem(row, 0, QStandardItem(str(matrix["id"])))
            model.setItem(row, 1, QStandardItem(matrix["name"]))
            model.setItem(row, 2, QStandardItem(matrix["matrix_type"]))
            model.setItem(row, 3, QStandardItem(matrix["description"] or ""))

        self.matrices_table.setModel(model)
        self.matrices_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

    def _on_edit_clicked(self):
        """Open edit project dialog."""
        # Stub for now or integrate with EditProjectDialog if available
        QMessageBox.information(
            self, "Edit Project", "Edit functionality not fully integrated yet."
        )

    def run_matrix_update(self):
        """Open ME update dialog (Public API)."""
        self._on_update_matrix()

    def run_calibration(self):
        """Open calibration dialog (Public API)."""
        self._on_run_calibration()

    def _on_update_matrix(self):
        """Open ME update dialog."""
        if not self.current_project_id:
            return

        from od_matrix_app.ui.dialogs.matrix_update_dialog import MatrixUpdateDialog

        dialog = MatrixUpdateDialog(self.current_project_id, self)
        dialog.matrix_saved.connect(self._on_matrix_saved)
        dialog.exec()

    def _on_matrix_saved(self):
        """Refresh content after save."""
        self._load_od_matrices_tab(self.current_project_id)
        # Also refresh assignment tab to pick up new matrix
        if hasattr(self.assignment_tab, "refresh_matrices"):
            self.assignment_tab.refresh_matrices()
        else:
            # Fallback re-set project to force reload
            self.assignment_tab.set_project(self.current_project_id)

    def _on_run_calibration(self):
        """Open calibration dialog."""
        if self.current_project_id is None:
            return

        logger.info(f"Opening calibration for project {self.current_project_id}")

        project = self.project_service.get_project(self.current_project_id)
        if not project:
            QMessageBox.warning(self, "Error", "Failed to load project.")
            return

        # Check minimum requirements
        zones = self.zone_service.get_zones_for_project(self.current_project_id)
        if len(zones) < 2:
            QMessageBox.warning(
                self, "Insufficient Data", "At least 2 zones required for calibration."
            )
            return

        from od_matrix_app.ui.dialogs.calibration_dialog import CalibrationDialog

        dialog = CalibrationDialog(self.current_project_id, project.name, self)
        result = dialog.exec()

        if result == QDialog.DialogCode.Accepted:
            # Refresh to show updated data (if calibration saved)
            self._load_calibration_tab(self.current_project_id)

    def _on_forensic_clicked(self):
        """Export forensic snapshot."""
        if not self.current_project_id:
            return
            
        folder = QFileDialog.getExistingDirectory(self, "Select Export Directory")
        if folder:
            try:
                zip_path = self.forensic_service.export_forensic_snapshot(self.current_project_id, folder)
                QMessageBox.information(self, "Success", f"Forensic Snapshot saved to:\n{zip_path}")
            except Exception as e:
                logger.error(f"Snapshot Failed: {e}")
                QMessageBox.critical(self, "Error", f"Snapshot Failed: {e}")
