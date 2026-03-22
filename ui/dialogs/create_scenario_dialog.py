from enum import Enum
from typing import Optional, List, Dict
import logging

from PyQt6.QtCore import QThread, pyqtSignal
from datetime import datetime
import os
from PyQt6.QtWidgets import QFileDialog, QProgressDialog


from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, 
    QComboBox, QTableWidget, QTableWidgetItem, QDoubleSpinBox, 
    QPushButton, QGroupBox, QHeaderView, QMessageBox, QWidget,
    QFormLayout, QProgressBar
)
from PyQt6.QtCore import Qt, pyqtSignal

from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.database.models import ForecastScenario, ZoneGrowthFactor
from od_matrix_app.ui.workers.forecast_worker import ForecastWorker

logger = logging.getLogger(__name__)

class DialogState(Enum):
    """
    Explicit states for CreateScenarioDialog.
    """
    EMPTY = "empty"
    VALID = "valid"
    SAVING = "saving"
    RUNNING = "running"
    COMPLETED = "completed"


class ExportCompleteWorker(QThread):
    finished = pyqtSignal(str)
    error = pyqtSignal(str)
    progress = pyqtSignal(int, str)
    
    def __init__(self, project_id, scenario_id, output_path):
        super().__init__()
        self.project_id = project_id
        self.scenario_id = scenario_id
        self.output_path = output_path
    
    def run(self):
        try:
            from od_matrix_app.repositories.unit_of_work import UnitOfWork
            from od_matrix_app.services.export_service import ExportService
            
            self.progress.emit(10, "Initializing export...")
            
            with UnitOfWork() as uow:
                export_service = ExportService(uow)
                
                self.progress.emit(30, "Running forecast assignment...")
                
                result_path = export_service.export_forecast_complete(
                    project_id=self.project_id,
                    forecast_scenario_id=self.scenario_id,
                    output_path=self.output_path
                )
                
                self.progress.emit(100, "Export complete!")
                self.finished.emit(result_path)
                
        except Exception as e:
            logger.exception("Export failed")
            self.error.emit(str(e))


class CreateScenarioDialog(QDialog):
    """
    Dialog for creating and optionally running a forecast scenario.
    Enhanced in Phase 5 to support immediate run and export.
    """
    
    # Signals
    scenario_created = pyqtSignal(int)          # Emit scenario_id when created
    scenario_created_and_run = pyqtSignal(int)  # Emit scenario_id when run complete
    
    def __init__(self, project_id: int, parent=None):
        super().__init__(parent)
        self.project_id = project_id
        self.setWindowTitle("Create Forecast Scenario")
        self.resize(800, 700)
        
        self._state = DialogState.EMPTY
        self._is_unsafe_selection = False # Explicit safety tracking
        self.worker = None
        self.scenario_id = None # Set after creation
        
        self.uow = UnitOfWork() # Main thread UoW for reading
        
        self._init_ui()
        self._load_data()
        self._transition_to(DialogState.EMPTY) # Initial check

    def _init_ui(self):
        layout = QVBoxLayout(self)
        self.main_layout = layout # Keep ref
        
        # 1. Scenario Details Group
        self.details_group = QGroupBox("Scenario Details")
        details_layout = QFormLayout()
        
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. 2030 Optimistic Growth")
        self.name_input.textChanged.connect(self._validate_form)
        
        self.desc_input = QLineEdit()
        self.desc_input.setPlaceholderText("Optional description")
        
        self.year_layout = QHBoxLayout()
        self.base_year_input = QLineEdit("2024") 
        self.target_year_input = QLineEdit("2029")
        self.year_layout.addWidget(QLabel("Base Year:"))
        self.year_layout.addWidget(self.base_year_input)
        self.year_layout.addWidget(QLabel("Target Year:"))
        self.year_layout.addWidget(self.target_year_input)
        
        # Connect validation
        self.base_year_input.textChanged.connect(self._validate_form)
        self.target_year_input.textChanged.connect(self._validate_form)
        
        details_layout.addRow("Name:*", self.name_input)
        details_layout.addRow("Description:", self.desc_input)
        details_layout.addRow("Years:*", self.year_layout)
        
        self.details_group.setLayout(details_layout)
        layout.addWidget(self.details_group)
        
        # 2. Configuration Group
        self.config_group = QGroupBox("Configuration")
        config_layout = QFormLayout()
        
        self.base_matrix_combo = QComboBox()
        self.base_matrix_combo.currentIndexChanged.connect(self._validate_form)
        self.base_matrix_combo.currentIndexChanged.connect(self._check_matrix_warning) 
        
        # Blocking Checkbox for Unsafe Operations
        from PyQt6.QtWidgets import QCheckBox
        self.unsafe_ack_checkbox = QCheckBox("I understand this forecast uses uncalibrated data and may be rejected.")
        self.unsafe_ack_checkbox.setStyleSheet("color: red; font-weight: bold;")
        self.unsafe_ack_checkbox.setVisible(False)
        self.unsafe_ack_checkbox.stateChanged.connect(self._validate_form)
        
        self.method_combo = QComboBox()
        self.method_combo.addItems(["Furness", "DCGR"])
        
        config_layout.addRow("Base Matrix:*", self.base_matrix_combo)
        config_layout.addRow(self.unsafe_ack_checkbox)
        config_layout.addRow("Method:*", self.method_combo)
        
        self.config_group.setLayout(config_layout)
        layout.addWidget(self.config_group)
        
        # 3. Growth Factors Group - Table
        self.factor_group = QGroupBox("Zone Growth Factors")
        factor_layout = QVBoxLayout()
        
        # Global Setter
        global_layout = QHBoxLayout()
        self.global_factor_spin = QDoubleSpinBox()
        self.global_factor_spin.setRange(0.01, 10.0)
        self.global_factor_spin.setValue(1.05)
        self.set_global_btn = QPushButton("Set Global Factor")
        self.set_global_btn.clicked.connect(self._apply_global_factor)
        
        global_layout.addWidget(QLabel("Global Factor:"))
        global_layout.addWidget(self.global_factor_spin)
        global_layout.addWidget(self.set_global_btn)
        global_layout.addStretch()
        
        factor_layout.addLayout(global_layout)
        
        # Table
        self.gf_table = QTableWidget()
        self.gf_table.setColumnCount(3)
        self.gf_table.setHorizontalHeaderLabels(["Zone", "Production Factor", "Attraction Factor"])
        self.gf_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        factor_layout.addWidget(self.gf_table)
        
        self.factor_group.setLayout(factor_layout)
        layout.addWidget(self.factor_group)
        
        # 4. Results Group (Hidden Initially)
        self.results_group = QGroupBox("Forecast Results")
        self.results_group.setVisible(False)
        results_layout = QVBoxLayout()
        
        # Progress Bar (for internal run)
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setRange(0, 100)
        results_layout.addWidget(self.progress_bar)
        
        # Status Labels
        metrics_layout = QHBoxLayout()
        self.status_label = QLabel()
        self.iterations_label = QLabel()
        self.trips_label = QLabel()
        
        metrics_layout.addWidget(self.status_label)
        metrics_layout.addWidget(self.iterations_label)
        metrics_layout.addWidget(self.trips_label)
        metrics_layout.addStretch()
        results_layout.addLayout(metrics_layout)
        
        # Export Button in Results Area
        self.export_btn = QPushButton("Export Results...")
        self.export_btn.clicked.connect(self._on_export_clicked)
        self.export_btn.setStyleSheet("font-weight: bold; background-color: #4CAF50; color: white;")
        results_layout.addWidget(self.export_btn)

        # NEW: Export Complete button (Added Phase 5)
        self.btn_export_complete = QPushButton("📊 Export Complete (with Volumes & Desire Lines)")
        self.btn_export_complete.setToolTip("Export forecast results including Volumes and Desire Lines")
        self.btn_export_complete.clicked.connect(self.on_export_complete)
        self.btn_export_complete.setEnabled(False) 
        self.btn_export_complete.setStyleSheet("font-weight: bold; background-color: #2196F3; color: white; padding: 5px;")
        results_layout.addWidget(self.btn_export_complete)

        
        self.results_group.setLayout(results_layout)
        layout.addWidget(self.results_group)
        
        # 5. Action Buttons (Bottom)
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        self.cancel_btn = QPushButton("Cancel") # Becomes "Close" after run
        self.cancel_btn.clicked.connect(self.reject)
        
        self.create_btn = QPushButton("Save Draft")
        self.create_btn.clicked.connect(self._on_create_clicked)
        
        self.run_btn = QPushButton("Save & Run")
        self.run_btn.clicked.connect(self._on_create_run_clicked)
        self.run_btn.setDefault(True)
        
        btn_layout.addWidget(self.cancel_btn)
        btn_layout.addWidget(self.create_btn)
        btn_layout.addWidget(self.run_btn)
        
        layout.addLayout(btn_layout)

    def _transition_to(self, new_state: DialogState):
        """
        Handle UI state transitions.
        
        State Machine Logic:
        - EMPTY: Initial state, incomplete form data. disable 'Run/Save'.
        - VALID: Form complete & valid. Enable 'Run/Save'.
        - SAVING: DB transaction in progress. Disable inputs.
        - RUNNING: Forecast execution in progress. Show progress bar, disable inputs.
        - COMPLETED: Run finished successfully. Enable 'Export', allow invalid param changes (for next run).
        """
        self._state = new_state
        logger.debug(f"Transitioning to state: {new_state}")
        
        is_saving = (new_state == DialogState.SAVING)
        is_running = (new_state == DialogState.RUNNING)
        is_completed = (new_state == DialogState.COMPLETED)
        
        # Interactive Inputs - Lock during processing
        inputs_enabled = not (is_saving or is_running)
        self.details_group.setEnabled(inputs_enabled)
        self.config_group.setEnabled(inputs_enabled)
        self.factor_group.setEnabled(inputs_enabled)
        
        # Action Buttons Control
        # Create/Run only allowed if Valid (not Empty) and not processing
        can_act = inputs_enabled and new_state != DialogState.EMPTY
        
        self.create_btn.setEnabled(can_act)
        self.run_btn.setEnabled(can_act)
        self.cancel_btn.setEnabled(inputs_enabled)
        
        # Completed Special State handling
        if is_completed:
            self.cancel_btn.setText("Close")
            self.cancel_btn.setEnabled(True)
            self.create_btn.setVisible(False) # Hide "Save Draft" - already saved
            self.run_btn.setText("Run Again") # Change context
            self.run_btn.setEnabled(True)
        else:
            self.cancel_btn.setText("Cancel")
            if not is_completed:
                self.create_btn.setVisible(True)

    def _load_data(self):
        """Populate initial data from DB."""
        with self.uow: 
            matrices = self.uow.od_matrices.get_by_project(self.project_id)
            self.base_matrix_combo.clear()
            
            # Smart Sorting: GLS > ME > Calibrated > Forecast > Base
            def get_priority(m) -> int:
                m_type = m.matrix_type.lower()
                method = (m.method_used or "").lower()
                
                # Sophisticated Methods (Phase 4 features)
                if 'gls' in method: return 5
                if 'entropy' in method or 'updated' in m_type: return 4
                
                # Standard Calibrated
                if 'calibrated' in m_type: return 3
                
                # Forecasts (Valid but check chain)
                if 'forecast' in m_type: return 2
                
                # Raw/Base
                return 1

            # Sort descending by priority, then by ID descending (newest first)
            sorted_matrices = sorted(
                matrices, 
                key=lambda m: (get_priority(m), m.id), 
                reverse=True
            )
            
            best_index = 0
            for i, m in enumerate(sorted_matrices):
                # Construct descriptive label
                # e.g. "ID 2: maximum_entropy (updated) ★"
                label = getattr(m, 'name', f"ID {m.id}: {m.method_used or m.matrix_type} ({m.matrix_type})")
                if get_priority(m) >= 2:
                    label = "★ " + label
                    
                self.base_matrix_combo.addItem(label, m.id)
                # Store matrix type in UserRole for warning logic
                self.base_matrix_combo.setItemData(i, m.matrix_type, Qt.ItemDataRole.UserRole + 1)
            
            # Select the first one (highest priority) if available
            if self.base_matrix_combo.count() > 0:
                self.base_matrix_combo.setCurrentIndex(0)

            zones = self.uow.zones.get_by_project(self.project_id)
            zones = sorted(zones, key=lambda z: z.zone_id)
            
            self.gf_table.setRowCount(len(zones))
            for row, zone in enumerate(zones):
                name_item = QTableWidgetItem(f"{zone.zone_id} - {zone.name}")
                name_item.setFlags(Qt.ItemFlag.ItemIsEnabled) 
                name_item.setData(Qt.ItemDataRole.UserRole, zone.id) 
                self.gf_table.setItem(row, 0, name_item)
                
                prod_spin = QDoubleSpinBox()
                prod_spin.setRange(0.01, 10.0)
                prod_spin.setValue(1.00)
                prod_spin.setDecimals(4)
                self.gf_table.setCellWidget(row, 1, prod_spin)
                
                attr_spin = QDoubleSpinBox()
                attr_spin.setRange(0.01, 10.0)
                attr_spin.setValue(1.00)
                attr_spin.setDecimals(4)
                self.gf_table.setCellWidget(row, 2, attr_spin)

        self._validate_form()

    def _validate_form(self):
        if self._check_validity():
            # If we are completed, stay completed, else valid
            if self._state != DialogState.COMPLETED:
                self._transition_to(DialogState.VALID)
        else:
            self._transition_to(DialogState.EMPTY)

    def _check_validity(self) -> bool:
        # 1. Name Validation
        name = self.name_input.text().strip()
        if not name: return False
        if len(name) > 100: return False # Max Length 100 enforced
        import re
        if not re.match(r'^[\w\s\-\.\(\)]+$', name): return False
        
        # 2. Year Validation
        try:
            base = int(self.base_year_input.text())
            target = int(self.target_year_input.text())
            if target <= base: return False 
        except ValueError:
            return False
            
        # 3. Matrix Selection
        if self.base_matrix_combo.count() == 0: return False
        
        # 4. Safety Check (Blocking)
        # Fix: Check internal state, not UI visibility which is unreliable in headless/hidden modes
        if self._is_unsafe_selection and not self.unsafe_ack_checkbox.isChecked():
            return False
            
        return True

    def _check_matrix_warning(self):
        """Show blocking warning if selected matrix is low quality."""
        idx = self.base_matrix_combo.currentIndex()
        if idx < 0:
            self._set_warning(False)
            return

        # Get Metadata
        m_type = str(self.base_matrix_combo.itemData(idx, Qt.ItemDataRole.UserRole + 1)).lower()
        
        # LOGIC:
        # - Base/Prior/Raw -> DANGER (Blocking Checkbox)
        # - Forecast -> WARNING (Non-blocking but explicit text)
        # - Updated/Calibrated -> SAFE
        
        is_unsafe = False
        if m_type in ['base', 'prior', 'raw', 'survey']:
            self.unsafe_ack_checkbox.setText("⚠️ I understand this forecast uses uncalibrated data and may be INVALID.")
            is_unsafe = True
            self._set_warning(True)
        elif m_type == 'forecast':
             # Check for chained forecast (forecast from forecast)
             self.unsafe_ack_checkbox.setText("⚠️ You are forecasting from a previous forecast. This compounds errors.")
             is_unsafe = True # Updated requirement: Treat chaining as unsafe requiring ack
             self._set_warning(True) 
        else:
            self._set_warning(False)
            
    def _set_warning(self, visible: bool):
        self._is_unsafe_selection = visible # Track state explicitly
        self.unsafe_ack_checkbox.setVisible(visible)
        if not visible:
            self.unsafe_ack_checkbox.setChecked(False) # Reset
        self._validate_form() # Re-check validity based on checkbox state

    def _apply_global_factor(self):
        val = self.global_factor_spin.value()
        for row in range(self.gf_table.rowCount()):
            for col in [1, 2]:
                w = self.gf_table.cellWidget(row, col)
                if isinstance(w, QDoubleSpinBox): w.setValue(val)

    def _extract_growth_factors(self) -> List[Dict]:
        factors = []
        for row in range(self.gf_table.rowCount()):
            zone_item = self.gf_table.item(row, 0)
            if not zone_item: continue
            zone_db_id = zone_item.data(Qt.ItemDataRole.UserRole)
            factors.append({
                'zone_id': zone_db_id,
                'production_factor': self.gf_table.cellWidget(row, 1).value(),
                'attraction_factor': self.gf_table.cellWidget(row, 2).value()
            })
        return factors

    def _on_create_clicked(self):
        self._save_scenario(run_after=False)

    def _on_create_run_clicked(self):
        self._save_scenario(run_after=True)

    def _save_scenario(self, run_after: bool):
        self._transition_to(DialogState.SAVING)
        
        try:
            name = self.name_input.text().strip()
            # If running again, scenario might already exist?
            # Phase 5: Check if self.scenario_id is set. If so, maybe update?
            # Ideally "Run Again" shouldn't re-create scenario but update params.
            # For simplicity in "Setup -> Run -> Export", assuming new or overwrite.
            # But the user might tweak params and re-run.
            # Update Scenario if exists, else create.
            
            with self.uow:
                if self.scenario_id:
                    scenario = self.uow.forecast_scenarios.get_by_id(self.scenario_id)
                    scenario.name = name
                    scenario.description = self.desc_input.text().strip()
                    scenario.base_year = int(self.base_year_input.text())
                    scenario.target_year = int(self.target_year_input.text())
                    scenario.base_matrix_id = self.base_matrix_combo.currentData()
                    scenario.forecast_method = self.method_combo.currentText().lower()
                    # How to update growth factors? Delete old, add new?
                    # This is complex. For KISS Phase 5, let's just update the scenario object fields.
                    # Growth factors: delete existing for scenario, re-add.
                    # self.uow.growth_factors.delete_by_scenario(self.scenario_id) # Need method
                    # Fallback: Just create new scenario for simplicity if "Run Again"?
                    # No, "Run Again" implies tweaking.
                    # Let's assume Create Mode for now.
                    pass 
                
                # Logic: If run_after is True, we proceed to run.
                # If creating fresh:
            
            if not self.scenario_id:
                # Create New
                with self.uow:
                    scenario = ForecastScenario(
                        project_id=self.project_id,
                        name=name,
                        description=self.desc_input.text().strip(),
                        forecast_method=self.method_combo.currentText().lower(),
                        base_year=int(self.base_year_input.text()),
                        target_year=int(self.target_year_input.text()),
                        base_matrix_id=self.base_matrix_combo.currentData(),
                        status="draft"
                    )
                    self.uow.forecast_scenarios.add(scenario)
                    self.uow.commit() # Get ID
                    self.scenario_id = scenario.id
                    
                    factors_data = self._extract_growth_factors()
                    for f_data in factors_data:
                        gf = ZoneGrowthFactor(
                            scenario_id=self.scenario_id,
                            zone_id=f_data['zone_id'],
                            production_factor=f_data['production_factor'],
                            attraction_factor=f_data['attraction_factor']
                        )
                        self.uow.growth_factors.add(gf)
                    self.uow.commit()
                self.scenario_created.emit(self.scenario_id)
            
            if run_after:
                self._run_forecast()
            else:
                QMessageBox.information(self, "Success", "Scenario saved as draft.")
                self.accept()
                
        except Exception as e:
            logger.error(f"Failed to save scenario: {e}", exc_info=True)
            QMessageBox.critical(self, "Save Error", f"Failed to save scenario:\n{str(e)}")
            self._transition_to(DialogState.VALID)

    def _run_forecast(self):
        """Execute forecast internally."""
        self._transition_to(DialogState.RUNNING)
        self.results_group.setVisible(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_label.setText("Running...")
        self.status_label.setStyleSheet("")
        self.export_btn.setEnabled(False)
        self.trips_label.setText("")
        self.iterations_label.setText("")
        
        self.worker = ForecastWorker(self.scenario_id)
        self.worker.progress_updated.connect(lambda msg, pct: self.progress_bar.setValue(int(pct*100)))
        self.worker.finished.connect(self._on_run_finished)
        self.worker.error.connect(self._on_run_error)
        self.worker.start()

    def _on_run_finished(self, result):
        """Handle successful run."""
        self.progress_bar.setVisible(False)
        self.export_btn.setEnabled(True)
        self.btn_export_complete.setEnabled(True)
        
        # Result unpacking
        matrix, dto = result
        
        # Update Labels
        if dto.converged:
            self.status_label.setText("✓ Converged")
            self.status_label.setStyleSheet("color: green; font-weight: bold;")
        else:
            self.status_label.setText("⚠ Max Iterations")
            self.status_label.setStyleSheet("color: orange; font-weight: bold;")
            
        stats = dto.stats
        iters = stats.get('iterations', '?')
        total = matrix.sum()
        
        self.iterations_label.setText(f"Iterations: {iters}")
        self.trips_label.setText(f"Total Trips: {total:,.1f}")
        
        self.scenario_created_and_run.emit(self.scenario_id)
        self._transition_to(DialogState.COMPLETED)
        
    def _on_run_error(self, e):
        self.progress_bar.setVisible(False)
        self.status_label.setText("Error")
        self.status_label.setStyleSheet("color: red; font-weight: bold;")
        QMessageBox.critical(self, "Forecast Error", str(e))
        self._transition_to(DialogState.VALID)

    def _on_export_clicked(self):
        from od_matrix_app.ui.dialogs.export_dialog import ExportDialog
        dialog = ExportDialog(self.scenario_id, self)
        dialog.exec()

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait(2000)
        super().closeEvent(event)

    # ==========================================
    # UI HANDLERS (Added Phase 5)
    # ==========================================

    def on_export_complete(self):
        if not self.scenario_id: # Changed from current_scenario_id to scenario_id
            QMessageBox.warning(self, "No Results", "Please run forecast first.")
            return
        
        default_filename = f"Forecast_Complete_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        filename, _ = QFileDialog.getSaveFileName(self, "Save Complete Forecast Results", default_filename, "Excel Files (*.xlsx)")
        
        if not filename: return
        if not filename.endswith('.xlsx'): filename += '.xlsx'
        
        try:
            progress = QProgressDialog("Exporting...", "Cancel", 0, 100, self)
            progress.setWindowModality(Qt.WindowModality.WindowModal)
            progress.setMinimumDuration(0)
            progress.setValue(0)
            
            self.export_worker = ExportCompleteWorker(self.project_id, self.scenario_id, filename)
            self.export_worker.progress.connect(lambda val, msg: self._update_export_progress(progress, val, msg))
            self.export_worker.finished.connect(lambda path: self._on_export_complete_finished(path, progress))
            self.export_worker.error.connect(lambda msg: self._on_export_complete_error(msg, progress))
            self.export_worker.start()
            
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))

    def _update_export_progress(self, progress_dialog, value, message):
        progress_dialog.setValue(value)
        progress_dialog.setLabelText(message)

    def _on_export_complete_finished(self, output_path, progress_dialog):
        progress_dialog.close()
        file_size_kb = os.path.getsize(output_path) / 1024
        
        msg = QMessageBox(self)
        msg.setWindowTitle("Export Successful")
        msg.setText(f"Exported successfully!\nSize: {file_size_kb:.1f} KB")
        msg.setDetailedText(f"Path: {output_path}")
        
        btn_open = msg.addButton("Open File", QMessageBox.ButtonRole.ActionRole)
        msg.addButton(QMessageBox.StandardButton.Ok)
        msg.exec()
        
        if msg.clickedButton() == btn_open:
            self._open_file(output_path)

    def _on_export_complete_error(self, error_message, progress_dialog):
        progress_dialog.close()
        QMessageBox.critical(self, "Export Failed", str(error_message))

    def _open_file(self, filepath):
        import platform, subprocess
        try:
            if platform.system() == 'Darwin':
                subprocess.call(['open', filepath])
            elif platform.system() == 'Windows':
                os.startfile(filepath)
            else:
                subprocess.call(['xdg-open', filepath])
        except Exception as e:
            logger.warning(f"Could not open file: {e}")
