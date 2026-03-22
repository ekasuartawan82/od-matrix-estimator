"""
Zone Table Model
================

Qt model for displaying zones in a table view.
"""

from typing import List
from PyQt6.QtCore import Qt, QAbstractTableModel, QModelIndex
from od_matrix_app.services.zone_service import ZoneInfo


class ZoneTableModel(QAbstractTableModel):
    """Model for displaying zone data in QTableView."""

    # Column indices
    COL_ID = 0
    COL_NAME = 1
    COL_TYPE = 2
    COL_PRODUCTION = 3
    COL_ATTRACTION = 4
    COL_CENTROID_X = 5
    COL_CENTROID_Y = 6

    COLUMN_HEADERS = [
        "Zone ID",
        "Name",
        "Type",
        "Production",
        "Attraction",
        "Centroid X",
        "Centroid Y",
    ]

    def __init__(self):
        super().__init__()
        self.zones: List[ZoneInfo] = []

    def rowCount(self, parent=QModelIndex()):
        """Return number of rows."""
        return len(self.zones)

    def columnCount(self, parent=QModelIndex()):
        """Return number of columns."""
        return len(self.COLUMN_HEADERS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        """Return header data."""
        if role == Qt.ItemDataRole.DisplayRole:
            if orientation == Qt.Orientation.Horizontal:
                return self.COLUMN_HEADERS[section]
            else:
                return str(section + 1)
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        """Return data for given index and role."""
        if not index.isValid():
            return None

        zone = self.zones[index.row()]
        column = index.column()

        if role == Qt.ItemDataRole.DisplayRole:
            if column == self.COL_ID:
                return str(zone.zone_id)
            elif column == self.COL_NAME:
                return zone.name
            elif column == self.COL_TYPE:
                return zone.zone_type.capitalize()
            elif column == self.COL_PRODUCTION:
                return f"{zone.production:.0f}"
            elif column == self.COL_ATTRACTION:
                return f"{zone.attraction:.0f}"
            elif column == self.COL_CENTROID_X:
                return f"{zone.centroid_x:.2f}"
            elif column == self.COL_CENTROID_Y:
                return f"{zone.centroid_y:.2f}"

        elif role == Qt.ItemDataRole.TextAlignmentRole:
            # Center-align numeric columns
            if column in [
                self.COL_ID,
                self.COL_PRODUCTION,
                self.COL_ATTRACTION,
                self.COL_CENTROID_X,
                self.COL_CENTROID_Y,
            ]:
                return Qt.AlignmentFlag.AlignCenter

        return None

    def update_zones(self, zones: List[ZoneInfo]):
        """
        Update model with new zone data.

        Args:
            zones: List of ZoneInfo objects
        """
        self.beginResetModel()
        self.zones = zones
        self.endResetModel()
