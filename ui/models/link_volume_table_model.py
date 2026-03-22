from PyQt6.QtCore import Qt, QAbstractTableModel, QModelIndex
from typing import List, Dict

class LinkVolumeTableModel(QAbstractTableModel):
    """
    Model for displaying link assignment results.
    Columns: Link ID, Observed, Modeled, Diff, GEH
    """
    
    COLUMNS = ["Link ID", "Observed", "Modeled", "Diff", "GEH"]
    
    def __init__(self, data: List[Dict] = None):
        super().__init__()
        self._data = data or []
        
    def set_data(self, data: List[Dict]):
        self.beginResetModel()
        self._data = data
        self.endResetModel()
        
    def rowCount(self, parent=QModelIndex()):
        return len(self._data)
        
    def columnCount(self, parent=QModelIndex()):
        return len(self.COLUMNS)
        
    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
            
        row = index.row()
        col = index.column()
        item = self._data[row]
        
        if role == Qt.ItemDataRole.DisplayRole:
            if col == 0: # Link ID
                return str(item['link_id'])
            elif col == 1: # Observed
                val = item.get('observed')
                return f"{val:.0f}" if val is not None else "-"
            elif col == 2: # Modeled
                return f"{item['modeled']:.0f}"
            elif col == 3: # Diff
                val = item.get('observed')
                if val is not None:
                     return f"{item.get('error', 0):.0f}"
                return "-"
            elif col == 4: # GEH
                val = item.get('observed')
                if val is not None:
                    return f"{item['geh']:.2f}"
                return "-"
                
        if role == Qt.ItemDataRole.BackgroundRole:
            # Color coding for GEH
            if col == 4:
                val = item.get('observed')
                if val is not None:
                    geh = item['geh']
                    if geh < 5.0:
                        return Qt.GlobalColor.green
                    elif geh < 10.0:
                        return Qt.GlobalColor.yellow
                    else:
                        return Qt.GlobalColor.red
                        
        return None
        
    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole:
            if orientation == Qt.Orientation.Horizontal:
                return self.COLUMNS[section]
        return None
