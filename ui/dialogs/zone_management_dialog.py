"""
Zone Management Dialog
======================

Modal dialog for managing project zones (Add/Edit/Delete).
"""

import logging
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QTableView,
    QMessageBox,
    QLabel,
    QHeaderView,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from od_matrix_app.services.zone_service import ZoneService
from od_matrix_app.ui.models.zone_table_model import ZoneTableModel
from od_matrix_app.ui.dialogs.add_zone_dialog import AddZoneDialog
from od_matrix_app.ui.dialogs.edit_zone_dialog import EditZoneDialog

logger = logging.getLogger(__name__)


class ZoneManagementDialog(QDialog):
    """Dialog for managing zones."""

    def __init__(self, project_id: int, project_name: str, parent=None):
        """
        Initialize dialog.

        Args:
            project_id: Project ID
            project_name: Project name (for display)
            parent: Parent widget
        """
        super().__init__(parent)
        self.project_id = project_id
        self.project_name = project_name
        self.zone_service = ZoneService()

        self.setWindowTitle(f"Manage Zones: {project_name}")
        self.setModal(True)
        self.resize(800, 500)

        self._setup_ui()
        self._load_zones()

    def _setup_ui(self):
        """Setup user interface."""
        layout = QVBoxLayout()

        # Header
        header_label = QLabel(f"Zones in Project: {self.project_name}")
        header_font = QFont()
        header_font.setPointSize(14)
        header_font.setBold(True)
        header_label.setFont(header_font)
        layout.addWidget(header_label)

        # Table view
        self.table_view = QTableView()
        self.table_model = ZoneTableModel()
        self.table_view.setModel(self.table_model)

        # Table settings
        self.table_view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table_view.setSelectionMode(QTableView.SelectionMode.SingleSelection)
        self.table_view.setAlternatingRowColors(True)
        self.table_view.setSortingEnabled(True)
        self.table_view.horizontalHeader().setStretchLastSection(True)

        layout.addWidget(self.table_view)

        # Action buttons
        button_layout = QHBoxLayout()

        self.add_button = QPushButton("Add Zone")
        self.add_button.clicked.connect(self._on_add_zone)
        button_layout.addWidget(self.add_button)

        self.edit_button = QPushButton("Edit Zone")
        self.edit_button.clicked.connect(self._on_edit_zone)
        button_layout.addWidget(self.edit_button)

        self.delete_button = QPushButton("Delete Zone")
        self.delete_button.clicked.connect(self._on_delete_zone)
        button_layout.addWidget(self.delete_button)

        button_layout.addStretch()

        self.close_button = QPushButton("Close")
        self.close_button.clicked.connect(self.accept)
        button_layout.addWidget(self.close_button)

        layout.addLayout(button_layout)

        self.setLayout(layout)

        # Initially disable edit/delete (no selection)
        self._update_button_states()

        # Connect selection changed
        self.table_view.selectionModel().selectionChanged.connect(
            self._on_selection_changed
        )

    def _load_zones(self):
        """Load zones from database."""
        logger.info(f"Loading zones for project {self.project_id}")

        try:
            zones = self.zone_service.get_zones_for_project(self.project_id)
            self.table_model.update_zones(zones)

            # Resize columns
            self.table_view.resizeColumnsToContents()

        except Exception as e:
            logger.error(f"Failed to load zones: {e}", exc_info=True)
            QMessageBox.critical(self, "Error", f"Failed to load zones: {str(e)}")

    def _on_selection_changed(self):
        """Handle table selection change."""
        self._update_button_states()

    def _update_button_states(self):
        """Enable/disable buttons based on selection."""
        has_selection = len(self.table_view.selectedIndexes()) > 0
        self.edit_button.setEnabled(has_selection)
        self.delete_button.setEnabled(has_selection)

    def _get_selected_zone_id(self) -> int:
        """
        Get zone_id of currently selected row.

        Note: Direct model access assumes no QSortFilterProxyModel.
        If sorting proxy added, use mapToSource() for index translation.
        """
        indexes = self.table_view.selectedIndexes()
        if not indexes:
            return None

        row = indexes[0].row()
        # Safe access via model's internal list
        if 0 <= row < len(self.table_model._zones):
            return self.table_model._zones[row].zone_id
        return None

    def _on_add_zone(self):
        """Handle add zone button."""
        logger.info("Add zone clicked")

        existing_ids = [z.zone_id for z in self.table_model._zones]

        dialog = AddZoneDialog(self.project_id, existing_ids, self)
        result = dialog.exec()

        if result == QDialog.DialogCode.Accepted:
            logger.info("Zone added, refreshing table")
            self._load_zones()

    def _on_edit_zone(self):
        """Handle edit zone button."""
        logger.info("Edit zone clicked")

        # Get selected zone
        indexes = self.table_view.selectedIndexes()
        if not indexes:
            return

        row = indexes[0].row()
        if not (0 <= row < len(self.table_model._zones)):
            return

        zone = self.table_model._zones[row]

        dialog = EditZoneDialog(self.project_id, zone, self)
        result = dialog.exec()

        if result == QDialog.DialogCode.Accepted:
            logger.info("Zone edited, refreshing table")
            self._load_zones()

    def _on_delete_zone(self):
        """Handle delete zone button."""
        logger.info("Delete zone clicked")

        indexes = self.table_view.selectedIndexes()
        if not indexes:
            return

        row = indexes[0].row()
        if not (0 <= row < len(self.table_model._zones)):
            return

        zone = self.table_model._zones[row]

        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Delete Zone {zone.zone_id}: {zone.name}?\n\n"
            "This action cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            success = self.zone_service.delete_zone(self.project_id, zone.zone_id)
            if success:
                logger.info(f"Zone {zone.zone_id} deleted")
                self._load_zones()
            else:
                QMessageBox.warning(self, "Error", "Failed to delete zone.")
