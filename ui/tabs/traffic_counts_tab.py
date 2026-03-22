"""
Traffic Counts Tab
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QMessageBox
)
import logging

from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.ui.widgets.traffic_counts_table import TrafficCountsTableWidget
from od_matrix_app.ui.dialogs.traffic_import_dialog import TrafficCountsImportDialog
from od_matrix_app.services.project_service import ProjectService

logger = logging.getLogger(__name__)

class TrafficCountsTab(QWidget):
    """
    Tab for managing traffic counts.
    """
    
    def __init__(self, project_id=None, parent=None):
        super().__init__(parent)
        self.project_id = project_id
        self.project_service = ProjectService()
        self.counts = []
        self.valid_link_ids = set() # Cached Set[int]
        
        self._setup_ui()
        if self.project_id:
            self._load_data()
            
    def set_project(self, project_id):
        self.project_id = project_id
        if self.project_id:
            self._load_data()
        else:
            self.counts = []
            self.valid_link_ids = set()
            self._refresh_display()
            
    def _setup_ui(self):
        """Setup UI."""
        layout = QVBoxLayout(self)
        
        # Table
        self.counts_table = TrafficCountsTableWidget()
        layout.addWidget(self.counts_table)
        
        # Actions
        btn_layout = QHBoxLayout()
        
        self.import_btn = QPushButton("Import Counts (Excel)")
        self.import_btn.clicked.connect(self._import_counts)
        btn_layout.addWidget(self.import_btn)
        
        btn_layout.addStretch()
        
        self.save_btn = QPushButton("Save Counts")
        self.save_btn.clicked.connect(self._save_counts)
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
        self.info_label = QLabel("No data loaded")
        layout.addWidget(self.info_label)
        
    def _load_data(self):
        """Load Network Link IDs and existing Counts."""
        if not self.project_id:
            return
            
        try:
            with UnitOfWork() as uow:
                # 1. Load Network Links (for validation and display lookup)
                links = uow.network_links.get_by_project(self.project_id)
                # Filter: Only allow 'road' links for traffic counts
                self.valid_link_ids = {
                    l.link_id for l in links 
                    if l.link_type == 'road'
                }
                # Create Metadata Map: link_id -> (from, to)
                self.link_metadata = {
                    l.link_id: (l.from_node, l.to_node) 
                    for l in links
                    if l.link_type == 'road'
                }
                
                # 2. Load Existing Counts
                db_counts = uow.traffic_counts.get_by_project(self.project_id)
                self.counts = db_counts
                
            self._refresh_display()
            
        except Exception as e:
            logger.error(f"Failed to load traffic counts: {e}")
            self.info_label.setText("Error loading data")

    def _refresh_display(self):
        """Refresh table."""
        if not self.valid_link_ids:
            self.info_label.setText("⚠ No Network Loaded - Counts will not be linked")
            self.import_btn.setEnabled(True)
            self.import_btn.setToolTip("You can import counts now, but they won't be linked to network.")
        else:
            self.import_btn.setEnabled(True)
            self.import_btn.setToolTip("")
            
            if self.counts:
                # Calculate Coverage
                n_links = len(self.valid_link_ids)
                n_counted = len({c.link.link_id for c in self.counts if c.link})
                coverage = (n_counted / n_links * 100) if n_links > 0 else 0
                
                self.info_label.setText(
                    f"Counts: {len(self.counts)} | "
                    f"Coverage: {n_counted}/{n_links} links ({coverage:.1f}%)"
                )
            else:
                 self.info_label.setText("No counts imported")
                 
        self.counts_table.load_counts(self.counts)

    def _import_counts(self):
        """Import dialog."""
        # Refresh data to ensure we have network links
        self._load_data()
        
        if not self.valid_link_ids:
             QMessageBox.warning(self, "No Network", "No network loaded. Counts will be imported but not linked to specific road segments.")
            
        dialog = TrafficCountsImportDialog(self.valid_link_ids, self)
        if dialog.exec() == TrafficCountsImportDialog.DialogCode.Accepted:
            self.imported_data = dialog.imported_data
            
            # Create dummy objects for display
            from types import SimpleNamespace
            temp_counts = []
            
            # Helper to mimic nested link object
            class DummyLink:
                def __init__(self, user_link_id, from_n, to_n):
                    self.link_id = user_link_id
                    self.from_node = from_n
                    self.to_node = to_n

            for i, d in enumerate(self.imported_data):
                dummy = SimpleNamespace()
                dummy.id = f"New-{i+1}"
                dummy.volume = d['volume']
                dummy.direction = d.get('direction', 'bidirectional')
                dummy.reliability = d.get('reliability', 'high')
                
                # Mock the relationship: count.link.link_id
                user_link_id = d['link_id']
                
                # Lookup metadata
                meta = self.link_metadata.get(user_link_id, ("?", "?"))
                dummy.link = DummyLink(user_link_id, meta[0], meta[1])
                
                temp_counts.append(dummy)
            
            # Reload table with dummies
            self.counts_table.load_counts(temp_counts)

            QMessageBox.information(
                self, 
                "Import Ready", 
                f"Loaded {len(self.imported_data)} counts. Click 'Save Counts' to commit."
            )
            self.info_label.setText(f"Pending Save: {len(self.imported_data)} counts imported")
            
    def _save_counts(self):
        """Save to DB."""
        if not hasattr(self, 'imported_data') or not self.imported_data:
            QMessageBox.warning(self, "No Data", "No new counts to save.")
            return

        try:
            self.project_service.save_traffic_counts(self.project_id, self.imported_data)
            
            QMessageBox.information(self, "Success", "Traffic counts saved.")
            self.imported_data = None
            self._load_data()
            
        except Exception as e:
            logger.error(f"Failed to save counts: {e}", exc_info=True)
            QMessageBox.critical(self, "Error", f"Failed to save counts: {str(e)}")
