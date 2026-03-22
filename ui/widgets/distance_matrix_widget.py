"""
Distance Matrix Display Widget
"""

from PyQt6.QtWidgets import QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView
from PyQt6.QtCore import Qt
import numpy as np

class DistanceMatrixWidget(QTableWidget):
    """
    Widget for displaying distance/time matrix.
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.matrix = None
        self.zone_ids = []
        
        # Read only
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    
    def load_matrix(self, matrix: np.ndarray, zone_ids: list):
        """
        Load and display matrix.
        
        Args:
            matrix: np.ndarray (n_zones x n_zones)
            zone_ids: List of zone IDs (integers)
        """
        self.matrix = matrix
        self.zone_ids = zone_ids
        
        n = len(zone_ids)
        self.setRowCount(n)
        self.setColumnCount(n)
        
        # Headers
        headers = [str(zid) for zid in zone_ids]
        self.setHorizontalHeaderLabels(headers)
        self.setVerticalHeaderLabels(headers)
        
        # Data
        for i in range(n):
            for j in range(n):
                value = matrix[i, j]
                item = QTableWidgetItem(f"{value:.2f}")
                
                # Highlight diagonal
                if i == j:
                    item.setBackground(Qt.GlobalColor.lightGray)
                
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.setItem(i, j, item)
        
        # Column widths
        # If matrix is large, we might not want to stretch. 
        # But for small matrices it's fine.
        if n < 20: 
            self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        else:
            self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
