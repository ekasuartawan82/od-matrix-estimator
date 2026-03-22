"""
Project Browser Widget
======================

Displays list of recent/all projects with metadata.
Allows selection and basic operations (open, delete).
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QLabel, QHBoxLayout, QMessageBox
)
from PyQt6.QtCore import pyqtSignal, Qt

from od_matrix_app.repositories.unit_of_work import UnitOfWork


class ProjectBrowser(QWidget):
    """
    Widget for browsing and selecting projects.
    
    Signals:
        project_selected: Emitted when user double-clicks project (sends project_id)
        project_deleted: Emitted when user deletes project (sends project_id)
    """
    
    project_selected = pyqtSignal(int)  # project_id
    project_deleted = pyqtSignal(int)   # project_id
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self._setup_ui()
        self._load_projects()
    
    def _setup_ui(self):
        """Create UI components."""
        layout = QVBoxLayout()
        
        # Title
        title = QLabel("<b>Recent Projects</b>")
        layout.addWidget(title)
        
        # Project list
        self.project_list = QListWidget()
        self.project_list.itemDoubleClicked.connect(self._on_project_double_clicked)
        layout.addWidget(self.project_list)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self._load_projects)
        button_layout.addWidget(self.refresh_button)
        
        self.delete_button = QPushButton("Delete")
        self.delete_button.clicked.connect(self._on_delete_clicked)
        self.delete_button.setEnabled(False)  # Disabled until selection
        button_layout.addWidget(self.delete_button)
        
        layout.addLayout(button_layout)
        
        # Enable delete button when item selected
        self.project_list.itemSelectionChanged.connect(
            lambda: self.delete_button.setEnabled(
                self.project_list.currentItem() is not None
            )
        )
        
        self.setLayout(layout)
    
    def _load_projects(self):
        """Load projects from database and populate list."""
        self.project_list.clear()
        
        try:
            with UnitOfWork() as uow:
                projects = uow.projects.get_recent(limit=20)
                
                for project in projects:
                    # Create list item with project name
                    item = QListWidgetItem(project.name)
                    
                    # Store project ID in item data
                    item.setData(Qt.ItemDataRole.UserRole, project.id)
                    
                    # Add tooltip with metadata
                    tooltip = f"""
                    Location: {project.location}
                    Year: {project.analysis_year}
                    Modified: {project.created_at.strftime('%Y-%m-%d %H:%M') if hasattr(project, 'created_at') else 'N/A'}
                    """
                    item.setToolTip(tooltip.strip())
                    
                    self.project_list.addItem(item)
        except Exception as e:
            # Fallback if DB err (e.g. init)
            print(f"Error loading projects: {e}")
            item = QListWidgetItem("Error loading projects")
            self.project_list.addItem(item)
    
    def _on_project_double_clicked(self, item: QListWidgetItem):
        """Handle project double-click (open project)."""
        project_id = item.data(Qt.ItemDataRole.UserRole)
        if project_id:
            self.project_selected.emit(int(project_id))
    
    def _on_delete_clicked(self):
        """Handle delete button click."""
        current_item = self.project_list.currentItem()
        if not current_item:
            return
        
        project_id = current_item.data(Qt.ItemDataRole.UserRole)
        project_name = current_item.text()
        
        # Confirm deletion
        reply = QMessageBox.question(
            self,
            "Confirm Deletion",
            f"Are you sure you want to delete project '{project_name}'?\n\n"
            "This action cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            # Delete from database
            try:
                with UnitOfWork() as uow:
                    project = uow.projects.get_by_id(project_id)
                    if project:
                        uow.projects.delete(project)
                        uow.commit()
                
                # Remove from list
                self.project_list.takeItem(self.project_list.row(current_item))
                
                # Emit signal
                self.project_deleted.emit(project_id)
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to delete project: {str(e)}")
    
    def refresh(self):
        """Public method to refresh project list."""
        self._load_projects()
