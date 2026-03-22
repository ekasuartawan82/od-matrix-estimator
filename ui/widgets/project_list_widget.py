"""
ui/widgets/project_list_widget.py
Project List Widget
===================

Widget for displaying and managing projects.
"""

from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QTableView,
    QMessageBox,
    QHeaderView,
    QAbstractItemView,
)
from PyQt6.QtCore import pyqtSignal
import logging

from od_matrix_app.services.project_service import ProjectService, ProjectSummary
from od_matrix_app.ui.models.project_table_model import ProjectTableModel

logger = logging.getLogger(__name__)


class ProjectListWidget(QWidget):
    """
    Widget for project list view.

    Displays projects in table, allows:
    - Open project (double-click or Open button)
    - Delete project (with confirmation)
    - Refresh list

    Signals:
        project_opened: Emitted when user opens project (passes project_id)
    """

    project_opened = pyqtSignal(int)  # Emits project_id

    def __init__(self, parent=None):
        super().__init__(parent)

        self.service = ProjectService()
        self.model = None

        self._setup_ui()
        self.refresh_projects()

    def _setup_ui(self):
        """Setup widget layout."""
        layout = QVBoxLayout()

        # Table view
        self.table_view = QTableView()
        self.table_view.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table_view.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table_view.setAlternatingRowColors(True)
        self.table_view.doubleClicked.connect(self.on_row_double_clicked)
        # Enable sorting? (Optional for now, Model is simple)

        # Connect selection change to button updates
        # Moved to refresh_projects after model is set

        # Buttons
        button_layout = QHBoxLayout()

        self.open_button = QPushButton("Open Project")
        self.open_button.clicked.connect(self.on_open_clicked)

        self.delete_button = QPushButton("Delete Project")
        self.delete_button.clicked.connect(self.on_delete_clicked)

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self.refresh_projects)

        button_layout.addWidget(self.open_button)
        button_layout.addWidget(self.delete_button)
        button_layout.addStretch()
        button_layout.addWidget(self.refresh_button)

        # Add to main layout
        layout.addWidget(self.table_view)
        layout.addLayout(button_layout)

        self.setLayout(layout)

        # Initial button states
        self._update_button_states()

    def refresh_projects(self):
        """Load projects from database and update table."""
        logger.info("Refreshing project list")

        projects = self.service.list_projects()

        if self.model is None:
            self.model = ProjectTableModel(projects)
            self.table_view.setModel(self.model)

            # Configure columns
            header = self.table_view.horizontalHeader()
            header.setStretchLastSection(True)
            # Resize modes (0=Interactive, 1=Fixed, 2=Stretch, 3=ResizeToContents)
            # Use ResizeToContents for compact columns, Stretch for Name/Location
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)  # Name
            header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)  # Location
            # Selection model might change when model is set
            self.table_view.selectionModel().selectionChanged.connect(
                self._update_button_states
            )
        else:
            self.model.update_projects(projects)

        self._update_button_states()

    def on_row_double_clicked(self, index):
        """Handle double-click on row."""
        if not index.isValid():
            return
        project = self.model.get_project(index.row())
        logger.info(f"Double-clicked project: {project.name}")
        self.project_opened.emit(project.id)

    def on_open_clicked(self):
        """Handle Open button click."""
        row = self._get_selected_row()
        if row < 0:
            QMessageBox.warning(
                self, "No Selection", "Please select a project to open."
            )
            return

        project = self.model.get_project(row)
        logger.info(f"Opening project: {project.name}")
        self.project_opened.emit(project.id)

    def on_delete_clicked(self):
        """Handle Delete button click."""
        row = self._get_selected_row()
        if row < 0:
            QMessageBox.warning(
                self, "No Selection", "Please select a project to delete."
            )
            return

        project = self.model.get_project(row)

        # Confirm deletion
        reply = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Delete project '{project.name}'?\n\nThis will delete all associated data (zones, networks, OD matrices, etc.)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,  # Default to No
        )

        if reply == QMessageBox.StandardButton.Yes:
            logger.info(f"Deleting project: {project.name}")
            success = self.service.delete_project(project.id)
            if success:
                QMessageBox.information(
                    self, "Deleted", f"Project '{project.name}' deleted successfully."
                )
                self.refresh_projects()
            else:
                QMessageBox.warning(self, "Error", "Failed to delete project.")

    def _update_button_states(self):
        """Enable/disable buttons based on selection."""
        # Need to check if model exists and has selection
        if self.model and self.table_view.selectionModel():
            has_selection = self.table_view.selectionModel().hasSelection()
        else:
            has_selection = False

        self.open_button.setEnabled(has_selection)
        self.delete_button.setEnabled(has_selection)

    def _get_selected_row(self):
        """Get currently selected row index, or -1 if none."""
        if not self.table_view.selectionModel():
            return -1

        selection = self.table_view.selectionModel()
        if not selection.hasSelection():
            return -1

        indexes = selection.selectedRows()
        if not indexes:
            return -1
        return indexes[0].row()
