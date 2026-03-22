"""
Project Dashboard
=================

Main view when project is loaded.
Shows project info and zone management.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QGroupBox, QMessageBox, QTabWidget
)

from PyQt6.QtCore import Qt
# from od_matrix_app.ui.widgets.zone_table_widget import ZoneTableWidget # No longer used here
from od_matrix_app.ui.tabs.zones_tab import ZonesTab
from od_matrix_app.ui.dialogs.create_scenario_dialog import CreateScenarioDialog
from od_matrix_app.ui.dialogs.update_dialog import UpdateDialog
from od_matrix_app.ui.workers.forecast_worker import ForecastWorker
from PyQt6.QtWidgets import QProgressDialog
from od_matrix_app.ui.tabs.network_tab import NetworkTab
from od_matrix_app.ui.tabs.distance_tab import DistanceTab
from od_matrix_app.ui.tabs.traffic_counts_tab import TrafficCountsTab
from od_matrix_app.services.project_service import ProjectService
from od_matrix_app.repositories.unit_of_work import UnitOfWork
import logging

logger = logging.getLogger(__name__)


class ProjectDashboard(QWidget):
    """
    Dashboard view for loaded project.
    
    Shows:
    - Project metadata
    - Zone editor
    - Actions (calibrate, validate)
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.project_id = None
        self.project_service = ProjectService()
        self._setup_ui()
    
    def _setup_ui(self):
        """Create dashboard UI."""
        layout = QVBoxLayout()
        
        # Project info section
        info_group = QGroupBox("Project Information")
        info_layout = QVBoxLayout()
        
        self.project_name_label = QLabel()
        self.project_location_label = QLabel()
        self.project_year_label = QLabel()
        
        # Style labels
        for lbl in [self.project_name_label, self.project_location_label, self.project_year_label]:
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        
        info_layout.addWidget(self.project_name_label)
        info_layout.addWidget(self.project_location_label)
        info_layout.addWidget(self.project_year_label)
        
        info_group.setLayout(info_layout)
        layout.addWidget(info_group)
        
        # Actions Group (Top Level)
        actions_group = QGroupBox("Actions")
        actions_layout = QHBoxLayout()
        
        self.calibrate_btn = QPushButton("Run Calibration")
        self.calibrate_btn.clicked.connect(self._run_calibration)
        self.calibrate_btn.setStyleSheet("""
            QPushButton {
                 background-color: #FF9800;
                 color: white;
                 font-weight: bold;
                 padding: 5px 15px;
            }
            QPushButton:hover {
                 background-color: #F57C00;
            }
        """)
        actions_layout.addWidget(self.calibrate_btn)
        
        self.assign_btn = QPushButton("Run Assignment")
        self.assign_btn.clicked.connect(self._run_assignment)
        self.assign_btn.setStyleSheet("""
            QPushButton {
                 background-color: #2196F3;
                 color: white;
                 font-weight: bold;
                 padding: 5px 15px;
            }
            QPushButton:hover {
                 background-color: #1976D2;
            }
        """)
        actions_layout.addWidget(self.assign_btn)
        
        self.update_btn = QPushButton("Update Matrix (MaxEnt)")
        self.update_btn.clicked.connect(self._run_update)
        self.update_btn.setStyleSheet("""
            QPushButton {
                 background-color: #4CAF50;
                 color: white;
                 font-weight: bold;
                 padding: 5px 15px;
            }
            QPushButton:hover {
                 background-color: #388E3C;
            }
        """)
        actions_layout.addWidget(self.update_btn)

        self.forecast_btn = QPushButton("New Forecast")
        self.forecast_btn.clicked.connect(self._run_forecast)
        self.forecast_btn.setStyleSheet("""
            QPushButton {
                 background-color: #9C27B0;
                 color: white;
                 font-weight: bold;
                 padding: 5px 15px;
            }
            QPushButton:hover {
                 background-color: #7B1FA2;
            }
        """)
        actions_layout.addWidget(self.forecast_btn)
        
        actions_layout.addStretch()
        actions_group.setLayout(actions_layout)
        layout.addWidget(actions_group)

        # Tab Widget for Data
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        
        # Zones Tab
        self.zones_tab = ZonesTab()
        self.tabs.addTab(self.zones_tab, "Zones")
        
        # Network Tab
        self.network_tab = NetworkTab()
        self.tabs.addTab(self.network_tab, "Network")
        
        # Distance Matrix Tab
        self.distance_tab = DistanceTab()
        self.tabs.addTab(self.distance_tab, "Distance Matrix")

        # Traffic Counts Tab
        self.counts_tab = TrafficCountsTab()
        self.tabs.addTab(self.counts_tab, "Traffic Counts")
        
        self.setLayout(layout)
    
    def _run_calibration(self):
        """Open calibration dialog."""
        if not self.project_id:
            return
            
        from od_matrix_app.ui.dialogs.calibration_dialog import CalibrationDialog
        dialog = CalibrationDialog(self.project_id, self)
        dialog.exec()
        
        # Reload to update status if needed
        self.load_project(self.project_id)
        
    def _run_assignment(self):
        """Open assignment dialog."""
        if not self.project_id:
            return
            
        from od_matrix_app.ui.dialogs.assignment_dialog import AssignmentDialog
        dialog = AssignmentDialog(self.project_id, self)
        dialog.exec()
        
    def _run_update(self):
        """Open update dialog."""
        if not self.project_id:
            return
            
        dialog = UpdateDialog(self.project_id, self)
        dialog.exec()
        
    def _run_forecast(self):
        """Open forecast creation dialog."""
        if not self.project_id:
            return
            
        dialog = CreateScenarioDialog(self.project_id, self)
        dialog.scenario_created_and_run.connect(self._handle_forecast_run)
        dialog.scenario_created.connect(self._handle_forecast_created)
        dialog.exec()
        
    def _handle_forecast_created(self, scenario_id: int):
        """Handle simple scenario creation (no run)."""
        QMessageBox.information(self, "Success", f"Forecast Scenario {scenario_id} created.")
        
    def _handle_forecast_run(self, scenario_id: int):
        """Handle creation and immediate execution request."""
        # 1. Setup Worker
        self._worker = ForecastWorker(scenario_id)
        
        # 2. Setup Progress Dialog
        progress = QProgressDialog("Running Forecast...", "Cancel", 0, 100, self)
        progress.setWindowTitle(f"Executing Scenario {scenario_id}")
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        
        # 3. Connect Signals
        self._worker.progress_updated.connect(lambda msg, pct: progress.setLabelText(msg))
        self._worker.progress_updated.connect(lambda msg, pct: progress.setValue(int(pct * 100)))
        
        self._worker.finished.connect(lambda res: progress.close())
        self._worker.finished.connect(lambda res: QMessageBox.information(self.parent(), "Success", "Forecast completed successfully!"))
        self._worker.finished.connect(self._worker.deleteLater)
        self._worker.finished.connect(lambda: setattr(self, '_worker', None)) # Cleanup ref
        
        self._worker.error.connect(lambda e: progress.close())
        self._worker.error.connect(lambda e: QMessageBox.critical(self, "Forecast Failed", str(e)))
        self._worker.error.connect(self._worker.deleteLater)
        self._worker.error.connect(lambda: setattr(self, '_worker', None))
        
        # Connect Cancel
        progress.canceled.connect(self._worker.cancel)
        
        # 4. Start
        self._worker.start()
    
    def load_project(self, project_id: int):
        """Load project data into dashboard."""
        self.project_id = project_id
        
        # Load project
        project = self.project_service.get_project(project_id)
        
        if project:
            self.project_name_label.setText(f"<b>Name:</b> {project.name}")
            self.project_location_label.setText(f"<b>Location:</b> {project.location}")
            self.project_year_label.setText(f"<b>Year:</b> {project.analysis_year}")
        else:
             self.project_name_label.setText("Error loading project")
        
        # Load data into tabs
        # Zones
        self.zones_tab.set_project(project_id)
        # Network
        self.network_tab.set_project(project_id)
        # Distance Matrix
        self.distance_tab.set_project(project_id)
        # Traffic Counts
        self.counts_tab.set_project(project_id)
    def closeEvent(self, event):
        """
        Ensure clean worker shutdown when dashboard closed.
        CRITICAL: Prevents orphan threads and memory leaks.
        """
        if hasattr(self, '_worker') and self._worker:
            if self._worker.isRunning():
                logger.info("Stopping active ForecastWorker on dashboard close...")
                self._worker.cancel()
                
                # Wait max 5 seconds
                if not self._worker.wait(5000):
                    logger.warning("Forcing worker termination...")
                    self._worker.terminate()
                    if not self._worker.wait(2000):
                        logger.error("Termination failed! Force proceeding...")
                
                self._worker.deleteLater()
                self._worker = None
        
        super().closeEvent(event)

