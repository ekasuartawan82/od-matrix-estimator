"""
Zones Tab
=========

Manages traffic analysis zones for the project.
Wraps ZoneTableWidget with Save/Import functionality.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
    QMessageBox, QGroupBox
)
import logging
from od_matrix_app.ui.widgets.zone_table_widget import ZoneTableWidget
from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.services.project_service import ProjectService

logger = logging.getLogger(__name__)


class ZonesTab(QWidget):
    """
    Tab for displaying and editing zones.
    """
    
    def __init__(self, project_id=None, parent=None):
        super().__init__(parent)
        self.project_id = project_id
        self.project_service = ProjectService()
        self._setup_ui()
        
        if self.project_id:
            self.load_data()
            
    def _setup_ui(self):
        """Setup tab layout."""
        layout = QVBoxLayout(self)
        
        # Table
        self.zone_table = ZoneTableWidget()
        layout.addWidget(self.zone_table)
        
        # Actions
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        self.save_btn = QPushButton("Save Zones")
        self.save_btn.clicked.connect(self._save_zones)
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
        
    def set_project(self, project_id):
        """Set current project and reload data."""
        self.project_id = project_id
        self.load_data()
        
    def load_data(self):
        """Load zones from database."""
        if not self.project_id:
            return
            
        try:
            with UnitOfWork() as uow:
                zones = uow.zones.get_by_project(self.project_id)
                self.zone_table.load_zone_data(zones)
        except Exception as e:
            logger.error(f"Failed to load zones: {e}")
            QMessageBox.warning(self, "Error", "Failed to load zone data.")
            
    def _save_zones(self):
        """Save zones to database."""
        if not self.project_id:
            return
        
        # Validate
        is_valid, error_msg = self.zone_table.validate_data()
        if not is_valid:
            QMessageBox.warning(self, "Validation Error", error_msg)
            return
        
        # Get zone data
        zones_data = self.zone_table.get_zone_data()
        
        try:
            # Sync Logic: Delete removed zones, Add/Update current zones
            with UnitOfWork() as uow:
                existing_zones = uow.zones.get_by_project(self.project_id)
                existing_ids = {z.zone_id for z in existing_zones}
                table_ids = {z['zone_id'] for z in zones_data}
                
                # Identify deleted
                to_delete = existing_ids - table_ids
                
                if to_delete:
                    for z_id in to_delete:
                        zone_to_del = uow.zones.get_by_zone_number(self.project_id, z_id)
                        if zone_to_del:
                            uow.zones.delete(zone_to_del)
                    uow.commit() # Commit deletions first
                    logger.info(f"Deleted {len(to_delete)} zones.")
            
            # Upsert
            self.project_service.add_zones_to_project(self.project_id, zones_data)
            
            QMessageBox.information(self, "Success", "Zones saved successfully!")
            self.load_data() # Refresh
            
        except Exception as e:
            logger.error(f"Failed to save zones: {e}", exc_info=True)
            QMessageBox.critical(self, "Error", f"Failed to save zones:\n\n{str(e)}")
