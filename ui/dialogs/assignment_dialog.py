from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QComboBox, QPushButton, 
    QTabWidget, QLabel, QMessageBox, QProgressBar,
    QGroupBox, QCheckBox, QDoubleSpinBox, QFormLayout, QWidget, QSpinBox
)
from od_matrix_app.services.assignment_service import AssignmentService
from od_matrix_app.workers.assignment_worker import AssignmentWorker
from od_matrix_app.ui.widgets.link_volume_table import LinkVolumeTableWidget
from od_matrix_app.ui.widgets.summary_stats_widget import SummaryStatsWidget
from od_matrix_app.repositories.unit_of_work import UnitOfWork
import logging
import numpy as np

logger = logging.getLogger(__name__)

class AssignmentDialog(QDialog):
    """
    Main dialog for running traffic assignment and viewing results.
    """
    def __init__(self, project_id: int, parent=None):
        super().__init__(parent)
        self.project_id = project_id
        self.setWindowTitle(f"Traffic Assignment & Validation - Project {project_id}")
        self.resize(1000, 700)
        
        self.setup_ui()
        self.load_od_matrices()
        
    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        # 1. Inputs
        input_layout = QHBoxLayout()
        input_layout.addWidget(QLabel("Select OD Matrix:"))
        self.matrix_combo = QComboBox()
        input_layout.addWidget(self.matrix_combo, 1)
        
        self.run_btn = QPushButton("Run Assignment")
        self.run_btn.clicked.connect(self.run_assignment)
        input_layout.addWidget(self.run_btn)
        
        layout.addLayout(input_layout)
        
        # 1.5 Settings
        settings_group = QGroupBox("Parameters")
        slayout = QFormLayout(settings_group)
        
        self.combo_method = QComboBox()
        self.combo_method.addItems(["All-or-Nothing (Fast)", "User Equilibrium (Accurate)"])
        self.combo_method.currentIndexChanged.connect(self._toggle_ue)
        self.combo_method.setToolTip("All-or-Nothing: Fast, ignores congestion\\nUser Equilibrium: Accurate, accounts for capacity")
        slayout.addRow("Method:", self.combo_method)
        
        self.ue_container = QWidget()
        uelayout = QHBoxLayout(self.ue_container)
        uelayout.setContentsMargins(0,0,0,0)
        
        self.chk_peak = QCheckBox("Scale to Peak Hour (Factor):")
        self.chk_peak.setChecked(True)
        self.chk_peak.setToolTip("Scale demand to peak hour (typically 8-12% of daily).\\nUse 0.10 for typical urban networks.")
        
        self.spin_peak = QDoubleSpinBox()
        self.spin_peak.setRange(0.01, 1.0)
        self.spin_peak.setValue(0.10)
        self.spin_peak.setSingleStep(0.01)
        
        uelayout.addWidget(self.chk_peak)
        uelayout.addWidget(self.spin_peak)
        
        # Max Iterations (Advanced)
        self.spin_max_iter = QSpinBox()
        self.spin_max_iter.setRange(10, 500)
        self.spin_max_iter.setValue(100)
        self.spin_max_iter.setToolTip("Maximum Frank-Wolfe iterations (Default: 100)")
        
        slayout.addRow(self.ue_container)
        slayout.addRow("Max Iterations (UE Only):", self.spin_max_iter)
        self.ue_container.hide()
        self.spin_max_iter.hide() # Hide for AoN
        
        layout.addWidget(settings_group)
        
        # 2. Progress
        self.progress = QProgressBar()
        self.progress.hide()
        layout.addWidget(self.progress)
        
        # 3. Results Tabs
        self.tabs = QTabWidget()
        
        # Tab 1: Summary
        self.summary_widget = SummaryStatsWidget()
        self.tabs.addTab(self.summary_widget, "Summary Statistics")
        
        # Tab 2: Link Volumes
        self.link_table = LinkVolumeTableWidget()
        self.tabs.addTab(self.link_table, "Link Volumes")
        
        layout.addWidget(self.tabs)
        
        # 4. Footer Actions
        footer = QHBoxLayout()
        self.save_btn = QPushButton("Save Validation")
        self.save_btn.clicked.connect(self.save_results)
        self.save_btn.setEnabled(False) # Enable after run
        footer.addWidget(self.save_btn)
        
        self.close_btn = QPushButton("Close")
        self.close_btn.clicked.connect(self.accept)
        footer.addWidget(self.close_btn)
        
        layout.addLayout(footer)
        
        self.current_results = None

    def _toggle_ue(self, index):
        is_ue = index == 1
        self.ue_container.setVisible(is_ue)
        self.spin_max_iter.setVisible(is_ue)

        
    def load_od_matrices(self):
        with UnitOfWork() as uow:
            # Load matrices for project
            matrices = uow.od_matrices.get_by_project(self.project_id)
            self.matrix_combo.clear()
            # Filter out empty matrices or warn user
            valid_matrices = []
            for m in matrices:
                # Calculate total trips
                try:
                    matrix_data = m.get_matrix_as_numpy()
                    total_trips = np.sum(matrix_data)
                except Exception as e:
                    logger.warning(f"Error reading matrix {m.id}: {e}")
                    total_trips = 0

                # Skip completely empty matrices
                if total_trips < 0.1:
                    logger.warning(f"Matrix {m.id} is empty (0 trips). Skipping.")
                    continue
                
                valid_matrices.append(m)
                # Apply visual prefix based on matrix type
                m_type = str(m.matrix_type).lower() if m.matrix_type else ""
                m_method = str(m.method_used).lower() if m.method_used else ""
                
                if 'maximum_entropy' in m_method or 'calibrated' in m_type:
                    icon = "✅"
                elif 'forecast' in m_type or 'target' in m_type:
                    icon = "📈"
                else:
                    icon = "📊"
                    
                label = f"{icon} ID {m.id}: {m.method_used or 'Unknown'} ({m.matrix_type}) - {int(total_trips)} trips"
                self.matrix_combo.addItem(label, userData=m.id)
                
            if not valid_matrices:
                self.run_btn.setEnabled(False)
                QMessageBox.warning(self, "No Valid Matrices", 
                                  "No matrices with trips > 0 found for this project.")
            else:
                # Find default matrix (Priority: maximum_entropy > calibrated > latest)
                default_idx = len(valid_matrices) - 1 # Fallback to latest
                for i, m in enumerate(valid_matrices):
                    m_type = str(m.matrix_type).lower() if m.matrix_type else ""
                    m_method = str(m.method_used).lower() if m.method_used else ""
                    
                    if 'maximum_entropy' in m_method:
                        default_idx = i
                        break  # Highest priority, stop searching
                    elif 'calibrated' in m_type:
                        default_idx = i # Set but keep searching for max_ent
                        
                self.matrix_combo.setCurrentIndex(default_idx)
                
    def run_assignment(self):
        matrix_id = self.matrix_combo.currentData()
        if not matrix_id:
            return
            
        self.run_btn.setEnabled(False)
        self.progress.setRange(0, 0) # Indeterminate
        self.progress.show()
        
        # Gather Params
        method = 'ue' if self.combo_method.currentIndex() == 1 else 'aon'
        peak_factor = None
        if method == 'ue' and self.chk_peak.isChecked():
            peak_factor = self.spin_peak.value()
            
            
        params = {
            'method': method,
            'peak_factor': peak_factor,
            'max_iterations': self.spin_max_iter.value(),
            'tolerance': 0.0001
        }
        
        self.worker = AssignmentWorker(self.project_id, matrix_id, params)
        self.worker.finished.connect(self.on_assignment_finished)
        self.worker.error.connect(self.on_assignment_error)
        self.worker.start()
        
    def on_assignment_finished(self, results):
        self.progress.hide()
        self.run_btn.setEnabled(True)
        self.current_results = results
        
        # Check if results contain error
        if 'error' in results:
            QMessageBox.critical(self, "Assignment Error", 
                               f"Assignment failed: {results['error']}")
            return
        
        # Validate required keys
        required_keys = ['rmse', 'link_results', 'geh_pass_rate']
        missing = [k for k in required_keys if k not in results]
        
        if missing:
            msg = f"Assignment returned incomplete data: missing {missing}"
            logger.error(msg)
            QMessageBox.critical(self, "Invalid Results", msg)
            return

        # Only enable save if we have valid results
        if results.get('link_results'):
            self.save_btn.setEnabled(True)
        else:
            self.save_btn.setEnabled(False)
        
        # Update Widgets
        self.summary_widget.update_stats(results)
        self.link_table.update_data(results['link_results'])
        
        # Switch to summary tab
        self.tabs.setCurrentIndex(0)
        
    def on_assignment_error(self, error):
        self.progress.hide()
        self.run_btn.setEnabled(True)
        QMessageBox.critical(self, "Assignment Error", f"Failed to run assignment: {error}")
        
    def save_results(self):
        if not self.current_results:
            return
            
        matrix_id = self.matrix_combo.currentData()
        service = AssignmentService()
        try:
            service.save_validation(matrix_id, self.current_results)
            QMessageBox.information(self, "Success", "Validation results saved successfully.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to save results: {e}")
