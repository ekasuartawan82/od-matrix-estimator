"""
Distance Matrix Tab
===================

Manages distance (impedance) matrices.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QMessageBox
)
import logging
import json
import numpy as np

from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.ui.widgets.distance_matrix_widget import DistanceMatrixWidget
from od_matrix_app.ui.dialogs.distance_import_dialog import DistanceImportDialog
from od_matrix_app.services.project_service import ProjectService

logger = logging.getLogger(__name__)

class DistanceTab(QWidget):
    """
    Tab for managing distance matrix.
    """
    
    def __init__(self, project_id=None, parent=None):
        super().__init__(parent)
        self.project_id = project_id
        self.project_service = ProjectService()
        self.matrix = None
        self.zone_ids = []
        
        self._setup_ui()
        if self.project_id:
            self._load_data()
            
    def set_project(self, project_id):
        """Set project and reload."""
        self.project_id = project_id
        if self.project_id:
            self._load_data()
        else:
            self.zone_ids = []
            self.matrix = None
            self._refresh_display()

    def _setup_ui(self):
        """Setup UI."""
        layout = QVBoxLayout(self)
        
        # Matrix Display
        self.matrix_widget = DistanceMatrixWidget()
        layout.addWidget(self.matrix_widget)
        
        # Actions
        btn_layout = QHBoxLayout()
        
        self.import_btn = QPushButton("Import Matrix (Excel/CSV)")
        self.import_btn.clicked.connect(self._import_matrix)
        btn_layout.addWidget(self.import_btn)
        
        btn_layout.addStretch()
        
        self.save_btn = QPushButton("Save Matrix")
        self.save_btn.clicked.connect(self._save_matrix)
        self.save_btn.setStyleSheet("""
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
        btn_layout.addWidget(self.save_btn)
        
        layout.addLayout(btn_layout)
        
        # Info
        self.info_label = QLabel("No matrix loaded")
        layout.addWidget(self.info_label)
        
    def _load_data(self):
        """Load zones and existing matrix."""
        if not self.project_id:
            return
            
        try:
            with UnitOfWork() as uow:
                # Load zones (sorted by ID)
                zones = uow.zones.get_by_project(self.project_id)
                self.zone_ids = sorted([z.zone_id for z in zones])
                
                # Load Existing Matrix (CostMatrix)
                # We assume only ONE 'distance' matrix for now per project or taking the latest.
                # CostMatrixRepository get_by_project returns list.
                matrices = uow.cost_matrices.get_by_project(self.project_id)
                dist_matrix = next((m for m in matrices if m.matrix_type == 'distance'), None)
                
                if dist_matrix:
                    self.matrix = np.array(json.loads(dist_matrix.matrix_data))
                else:
                    self.matrix = None
                    
            self._refresh_display()
            
        except Exception as e:
            logger.error(f"Failed to load distance data: {e}")
            self.info_label.setText("Error loading data")
            
    def _refresh_display(self):
        """Update widget."""
        if self.matrix is not None and self.zone_ids:
            self.matrix_widget.load_matrix(self.matrix, self.zone_ids)
            self.info_label.setText(f"Distance Matrix: {len(self.zone_ids)}x{len(self.zone_ids)}")
        else:
            # If we have zones but no matrix, clear table or show empty structure?
            # Widget handles empty.
            if self.zone_ids:
                # Show empty grid?
                # For now just clear.
                self.matrix_widget.setRowCount(0)
                self.matrix_widget.setColumnCount(0)
                self.info_label.setText(f"No matrix found (Zones: {len(self.zone_ids)})")
            else:
                 self.info_label.setText("No zones defined in project")

    def _import_matrix(self):
        """Open import dialog."""
        # Refresh data to ensure we have latest zones
        self._load_data()
        
        if not self.zone_ids:
            QMessageBox.warning(self, "Error", "Project has no zones defined yet.")
            return
            
        dialog = DistanceImportDialog(self.zone_ids, self)
        if dialog.exec() == DistanceImportDialog.DialogCode.Accepted:
            self.imported_matrix = dialog.matrix
            
            # Preview in table?
            # Yes, let's show it.
            self.matrix_widget.load_matrix(self.imported_matrix, self.zone_ids)
            self.info_label.setText("Previewing Imported Matrix (Not Saved)")
            
    def _save_matrix(self, matrix_data=None):
        """Save matrix to database."""
        # If matrix_data passed (from args), use it. Else check imported.
        # But usually we save what is "current" or "imported".
        # If user just imported, `imported_matrix` exists.
        # If user is viewing existing, `save` might just re-save?
        # Let's assume we save `imported_matrix` if available, or `matrix` if modified?
        # Since widget is read-only, only Import changes it.
        
        target_matrix = getattr(self, 'imported_matrix', None)
        
        if target_matrix is None:
            QMessageBox.warning(self, "No Changes", "No new matrix imported to save.")
            return
            
        try:
            # Pass numpy array to service
            self.project_service.save_cost_matrix(
                self.project_id, 
                target_matrix,
                matrix_type='distance'
            )
            
            QMessageBox.information(self, "Success", "Distance matrix saved.")
            self.imported_matrix = None # Clear pending
            self._load_data() # Reload
            
        except Exception as e:
            logger.error(f"Failed to save matrix: {e}", exc_info=True)
            QMessageBox.critical(self, "Error", f"Failed to save matrix: {str(e)}")
