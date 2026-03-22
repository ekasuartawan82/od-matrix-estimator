from PyQt6.QtWidgets import QWidget, QVBoxLayout, QTableView, QHeaderView, QLabel, QHBoxLayout, QPushButton
from od_matrix_app.ui.models.link_volume_table_model import LinkVolumeTableModel
from typing import List, Dict

class LinkVolumeTableWidget(QWidget):
    """
    Widget to display assignment results in a table.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self.model = LinkVolumeTableModel()
        self.table_view.setModel(self.model)
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Header / Stats
        self.header_label = QLabel("Link Volumes")
        layout.addWidget(self.header_label)
        
        # Table
        self.table_view = QTableView()
        self.table_view.setAlternatingRowColors(True)
        self.table_view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table_view)
        
        # Export Actions (Placeholder)
        btn_layout = QHBoxLayout()
        self.export_btn = QPushButton("Export to CSV")
        btn_layout.addStretch()
        btn_layout.addWidget(self.export_btn)
        layout.addLayout(btn_layout)
        
    def update_data(self, link_results: List[Dict]):
        """Update table with new results."""
        self.model.set_data(link_results)
        self.header_label.setText(f"Link Volumes ({len(link_results)} links)")
