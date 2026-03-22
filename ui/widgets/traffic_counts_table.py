"""
Traffic Counts Table Widget
"""

from PyQt6.QtWidgets import QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
from PyQt6.QtCore import Qt

class TrafficCountsTableWidget(QTableWidget):
    """
    Table for displaying traffic counts.
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_table()
    
    def _setup_table(self):
        """Setup table columns."""
        self.setColumnCount(6)
        self.setHorizontalHeaderLabels([
            "Count ID", "Link ID", "Link Name", 
            "Volume", "Direction", "Reliability"
        ])
        
        # Columns
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setAlternatingRowColors(True)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        
    def load_counts(self, counts, link_map=None):
        """
        Load counts into table.
        
        Args:
            counts: List of TrafficCount objects
            link_map: Dict {link_id: link_name} for lookup. If None, show ID only.
        """
        self.setRowCount(len(counts))
        
        for row, count in enumerate(counts):
            # Count ID
            item_id = QTableWidgetItem(str(count.id))
            item_id.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setItem(row, 0, item_id)
            
            # Link ID
            # Assuming count.link relationship exists or count.link_id matches.
            # count.link is relevant if ORM loaded. 
            # If we use link_id field:
            # We need to handle if count.link is not populated eagerly.
            # Using count.link_id (Foreign Key to PK) -> we might want USER link_id.
            # TrafficCount model: link_id is FK to NetworkLink.id.
            # We need NetworkLink.link_id (User ID).
            # If lazy loading issues occur, we might show internal ID or require join.
            # Ideally `ProjectService` provides counts with joined links.
            # For now, let's assume `count.link` is available or we use `link_map` to resolve.
            
            link_display_id = "?"
            link_name = ""
            
            if hasattr(count, 'link') and count.link:
                link_display_id = str(count.link.link_id)
                # Naive name construction if not stored
                from_n = getattr(count.link, 'from_node', '?')
                to_n = getattr(count.link, 'to_node', '?')
                link_name = f"Node {from_n} -> Node {to_n}"
            
            # Allow override via map if provided (e.g. for efficient bulk display)
            # map: {network_link.id (PK): (user_link_id, name)}?
            
            item_lid = QTableWidgetItem(link_display_id)
            item_lid.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setItem(row, 1, item_lid)
            
            # Link Name / Description
            item_name = QTableWidgetItem(link_name)
            self.setItem(row, 2, item_name)
            
            # Volume
            item_vol = QTableWidgetItem(f"{count.volume:.0f}")
            item_vol.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.setItem(row, 3, item_vol)
            
            # Direction
            item_dir = QTableWidgetItem(str(count.direction or 'By Direction'))
            item_dir.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setItem(row, 4, item_dir)
            
            # Reliability
            item_rel = QTableWidgetItem(str(count.reliability or 'High'))
            item_rel.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.setItem(row, 5, item_rel)
