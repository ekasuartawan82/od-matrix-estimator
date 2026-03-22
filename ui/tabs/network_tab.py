"""
Network Tab
===========

Manages network links for the project.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QMessageBox
)
import logging

from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.ui.widgets.network_table import NetworkTableWidget
from od_matrix_app.ui.dialogs.network_import_dialog import NetworkImportDialog
from od_matrix_app.services.project_service import ProjectService

logger = logging.getLogger(__name__)

class NetworkTab(QWidget):
    """
    Tab for managing transportation network.
    """
    
    def __init__(self, project_id=None, parent=None):
        super().__init__(parent)
        self.project_id = project_id
        self.links = []
        self.project_service = ProjectService()
        
        self._setup_ui()
        if self.project_id:
            self._load_network()
    
    def set_project(self, project_id):
        """Set project ID and reload."""
        self.project_id = project_id
        if self.project_id:
            self._load_network()
        else:
            self.links = []
            self._refresh_display()

    def _setup_ui(self):
        """Setup tab UI."""
        layout = QVBoxLayout(self)
        
        # Table
        self.network_table = NetworkTableWidget()
        layout.addWidget(self.network_table)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        self.import_button = QPushButton("Import from Excel")
        self.import_button.clicked.connect(self._import_network)
        button_layout.addWidget(self.import_button)
        
        button_layout.addStretch()
        
        # Save button - initially disabled or enabled based on dirty state?
        # For simplicity, enabled if links exist? OR always enabled?
        # The instruction implies "Save" persists the imported data.
        self.save_button = QPushButton("Save Network")
        self.save_button.clicked.connect(self._save_network)
        self.save_button.setStyleSheet("""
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
        button_layout.addWidget(self.save_button)
        
        layout.addLayout(button_layout)
        
        # Summary
        self.summary_label = QLabel("No network loaded")
        layout.addWidget(self.summary_label)
    
    def _load_network(self):
        """Load existing network from database."""
        if not self.project_id:
            return
            
        try:
            with UnitOfWork() as uow:
                # Load models
                self.links = uow.network_links.get_by_project(self.project_id)
                self._refresh_display()
        except Exception as e:
            logger.error(f"Failed to load network: {e}")
            self.summary_label.setText("Error loading network")
    
    def _refresh_display(self):
        """Refresh table and summary."""
        self.network_table.load_links(self.links)
        
        if self.links:
            self.summary_label.setText(
                f"Network: {len(self.links)} links"
            )
        else:
            self.summary_label.setText("No network loaded")
    
    def _import_network(self):
        """Import network from Excel."""
        # Warning about replacement
        if self.links:
             reply = QMessageBox.warning(
                 self, 
                 "Full Replacement Warning",
                 "Importing a new network will COMPLETELY REPLACE the existing network data.\n\n"
                 "Are you sure you want to proceed?",
                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel
             )
             if reply == QMessageBox.StandardButton.Cancel:
                 return

        dialog = NetworkImportDialog(self)
        
        if dialog.exec() == NetworkImportDialog.DialogCode.Accepted:
            # Dialog returns raw dicts
            self.imported_data = dialog.imported_data
            
            # We display preview? Or just update memory?
            # NetworkTableWidget expects `NetworkLink` objects (Models).
            # self.imported_data is List[Dict].
            # We cannot easily display dicts in the table designed for models unless we adapt it.
            # OR we create temporary NetworkLink objects (detached).
            # Creating detached objects is fine.
            
            # Temporary conversion for display
            from od_matrix_app.database.models import NetworkLink
            # Create dummy objects for display
            from types import SimpleNamespace
            temp_links = []
            for d in self.imported_data:
                # Create a namespace that mimics NetworkLink model
                dummy = SimpleNamespace()
                dummy.link_id = d['link_id']
                # The table expects .from_node property behavior, but for dummy we just set values
                dummy.from_node = d['from_node']
                dummy.to_node = d['to_node']
                dummy.length = d['length_km'] # Model uses .length
                dummy.length_km = d['length_km'] # Keep alias for robustness
                dummy.speed_kmh = d['speed_kmh']
                dummy.lanes = d.get('lanes', 1)
                dummy.road_type = d.get('road_type', '')
                temp_links.append(dummy)
            
            # Refresh Table
            self.network_table.load_links(temp_links)

            # For now, I'll store the imported dicts and allow saving.
            # Displaying them requires either fixing Table or creating Fake objects.
            # I will create a simple Namespace object or Mock object for display.
            
            QMessageBox.information(
                self,
                "Import Ready",
                f"Loaded {len(self.imported_data)} links. Click 'Save Network' to commit to database."
            )
            # Toggle display mode?
            # Simpler: Save immediately? 
            # The pattern in ZonesTab was Table -> Edit -> Save.
            # Here: Import -> (Preview?) -> Save.
            # Let's save immediately for simplicity in "Import" workflow?
            # Or store in `self.pending_save_data`.
            self.pending_save_data = self.imported_data
            self.summary_label.setText(f"Pending Save: {len(self.imported_data)} links imported from Excel")
            
    
    def _save_network(self):
        """Save network to database."""
        if not hasattr(self, 'pending_save_data') or not self.pending_save_data:
            QMessageBox.warning(self, "No Data", "No imported network to save.")
            return
        
        try:
            # Call service to save
            self.project_service.save_network(self.project_id, self.pending_save_data)
            
            QMessageBox.information(
                self,
                "Save Success",
                f"Saved {len(self.pending_save_data)} links."
            )
            
            # Clear pending
            self.pending_save_data = None
            
            # Reload from DB
            self._load_network()
            
        except Exception as e:
            logger.error(f"Failed to save network: {e}", exc_info=True)
            QMessageBox.critical(
                self,
                "Save Error",
                f"Failed to save network: {str(e)}"
            )
