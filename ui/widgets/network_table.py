"""
Network Links Table Widget
"""

from PyQt6.QtWidgets import QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
from PyQt6.QtCore import Qt, pyqtSignal

class NetworkTableWidget(QTableWidget):
    """
    Table for displaying network links.
    """
    link_edit_requested = pyqtSignal(int)

    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_table()
    
    def _setup_table(self):
        """Setup table columns and formatting."""
        self.setColumnCount(7)
        self.setHorizontalHeaderLabels([
            "Link ID", "From Node", "To Node", 
            "Length (km)", "Speed (km/h)", "Lanes", "Type"
        ])
        
        # Column widths
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        # Read-only behavior mainly, though we might allow edits later
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setAlternatingRowColors(True)
        self.doubleClicked.connect(self._on_date_double_clicked)
        
    def _on_date_double_clicked(self, index):
        """Handle double click to edit."""
        # Get Link ID from column 0
        row = index.row()
        item = self.item(row, 0)
        if item:
            try:
                link_id = int(item.text())
                self.link_edit_requested.emit(link_id)
            except ValueError:
                pass
    
    def load_links(self, links):
        """
        Load network links into table.
        
        Args:
            links: List of NetworkLink objects (SQLAlchemy models)
        """
        self.setRowCount(len(links))
        
        for row, link in enumerate(links):
            # Items need to be non-editable by default? 
            # For now standard items.
            
            # Link ID
            item_id = QTableWidgetItem(str(link.link_id))
            item_id.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setItem(row, 0, item_id)
            
            # From
            item_u = QTableWidgetItem(str(link.from_node))
            item_u.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setItem(row, 1, item_u)
            
            # To
            item_v = QTableWidgetItem(str(link.to_node))
            item_v.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setItem(row, 2, item_v)
            
            # Length (Model uses .length)
            val = getattr(link, 'length', getattr(link, 'length_km', 0.0))
            item_len = QTableWidgetItem(f"{val:.2f}")
            item_len.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.setItem(row, 3, item_len)
            
            # Speed
            item_spd = QTableWidgetItem(f"{link.speed_kmh:.0f}")
            item_spd.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.setItem(row, 4, item_spd)
            
            # Lanes
            item_lanes = QTableWidgetItem(str(link.lanes))
            item_lanes.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setItem(row, 5, item_lanes)
            
            # Type
            item_type = QTableWidgetItem(str(link.road_type or ""))
            self.setItem(row, 6, item_type)
