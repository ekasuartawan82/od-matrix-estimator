"""
Main Window Presenter
=====================

Coordinates between MainWindow (view) and Services (model).
Contains application logic but no UI code.
"""

from od_matrix_app.services.project_service import ProjectService


class MainPresenter:
    """
    Presenter for MainWindow following MVP pattern.
    
    Responsibilities:
    - Handle user actions from view
    - Coordinate with services
    - Update view based on results
    - Manage application state
    """
    
    def __init__(self, view):
        """
        Initialize presenter.
        
        Args:
            view: MainWindow instance
        """
        self.view = view
        self.project_service = ProjectService()
        self.current_project_id = None
        
        # Connect view signals to handler methods
        self._connect_signals()
    
    def _connect_signals(self):
        """Connect view signals to presenter methods."""
        self.view.new_project_requested.connect(self._handle_new_project)
        self.view.open_project_requested.connect(self._handle_open_project)
        self.view.close_project_requested.connect(self._handle_close_project)
    
    def _handle_new_project(self):
        """Handle new project request from view."""
        from od_matrix_app.ui.dialogs.project_dialog import ProjectDialog
        from PyQt6.QtWidgets import QDialog
        
        dialog = ProjectDialog(self.view)
        
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # Dialog handles creation and emits signal, but we can also manually refresh/open here if needed.
            # The dialog emits 'project_created(int)', but we are using exec() blocking call.
            # If we connected the signal, it might be cleaner, but standard dialog usage usually checks result.
            # The ProjectDialog implementation emits signal AND accepts.
            # Let's see if we can get the ID from dialog.
            
            project_id = dialog.created_project_id
            if project_id:
                # Refresh browser
                self.view.project_browser.refresh()
                # Open the new project
                self._handle_open_project(project_id)
    
    def _handle_open_project(self, project_id: int):
        """
        Handle open project request.
        
        Args:
            project_id: ID of project to open
        """
        try:
            # Load project from database
            project = self.project_service.get_project(project_id)
            
            if not project:
                self.view.show_error(
                    "Project Not Found",
                    f"Project with ID {project_id} not found in database."
                )
                return
            
            # Update current project
            self.current_project_id = project_id
            
            # Update view
            self.view.set_project_loaded(project.name)
            self.view.show_project_dashboard(project_id)
            
        except Exception as e:
            self.view.show_error(
                "Error Opening Project",
                f"An error occurred while opening the project:\n\n{str(e)}"
            )
    
    def _handle_close_project(self):
        """Handle close project request."""
        # TODO: Check for unsaved changes
        
        self.current_project_id = None
        self.view.set_welcome_screen()
