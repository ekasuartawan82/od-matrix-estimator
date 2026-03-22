"""
ui/models/project_table_model.py
Project Table Model
===================

Qt Model for displaying projects in QTableView.
"""

from typing import List, Any
from PyQt6.QtCore import QAbstractTableModel, Qt, QModelIndex, QVariant
from datetime import datetime

from od_matrix_app.services.project_service import ProjectSummary


class ProjectTableModel(QAbstractTableModel):
    """
    Table model for project list.

    Columns:
    0 - Name
    1 - Location
    2 - Status
    3 - Quality Tier
    4 - Zones
    5 - Modified Date
    """

    # Column definitions
    COL_NAME = 0
    COL_LOCATION = 1
    COL_STATUS = 2
    COL_TIER = 3
    COL_ZONES = 4
    COL_MODIFIED = 5

    COLUMN_HEADERS = [
        "Project Name",
        "Location",
        "Status",
        "Quality",
        "Zones",
        "Last Modified",
    ]

    def __init__(self, projects: List[ProjectSummary]):
        super().__init__()
        self._projects = projects

    def rowCount(self, parent=QModelIndex()):
        """Return number of rows (projects)."""
        return len(self._projects)

    def columnCount(self, parent=QModelIndex()):
        """Return number of columns."""
        return len(self.COLUMN_HEADERS)

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        """
        Return data for given index and role.
        """
        if not index.isValid():
            return QVariant()

        if role == Qt.ItemDataRole.TextAlignmentRole:
            column = index.column()
            # Center align numbers and status
            if column in [
                self.COL_STATUS,
                self.COL_TIER,
                self.COL_ZONES,
                self.COL_MODIFIED,
            ]:
                return Qt.AlignmentFlag.AlignCenter
            return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter

        if role != Qt.ItemDataRole.DisplayRole:
            return QVariant()

        project = self._projects[index.row()]
        column = index.column()

        if column == self.COL_NAME:
            return project.name
        elif column == self.COL_LOCATION:
            return project.location
        elif column == self.COL_STATUS:
            return project.status.capitalize() if project.status else "Unknown"
        elif column == self.COL_TIER:
            if project.quality_tier is not None:
                return f"Tier {project.quality_tier}"
            return "Not Validated"
        elif column == self.COL_ZONES:
            return str(project.zone_count)
        elif column == self.COL_MODIFIED:
            if project.modified_at:
                return project.modified_at.strftime("%Y-%m-%d %H:%M")
            return "-"

        return QVariant()

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        """Return header labels."""
        if role != Qt.ItemDataRole.DisplayRole:
            return QVariant()

        if orientation == Qt.Orientation.Horizontal:
            return self.COLUMN_HEADERS[section]
        else:
            # Row numbers
            return str(section + 1)

    def get_project(self, row: int) -> ProjectSummary:
        """Get project at given row."""
        return self._projects[row]

    def update_projects(self, projects: List[ProjectSummary]):
        """
        Update model with new project list.
        Notifies view of data change.
        """
        self.beginResetModel()
        self._projects = projects
        self.endResetModel()

    def remove_project(self, row: int):
        """Remove project at row."""
        self.beginRemoveRows(QModelIndex(), row, row)
        del self._projects[row]
        self.endRemoveRows()
