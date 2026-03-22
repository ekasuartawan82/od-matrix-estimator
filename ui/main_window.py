"""
Main Application Window
=======================

Central hub for the OD Matrix Estimation application.
Implements QMainWindow with menu bar, tool bar, dock widgets, and central area.
"""

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QMenuBar, QMenu, QToolBar, QStatusBar, QDockWidget,
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QMenuBar, QMenu, QToolBar, QStatusBar, QDockWidget,
    QStackedWidget, QMessageBox, QLabel, QInputDialog,
    QFileDialog
)
from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtCore import Qt, pyqtSignal
import os

from od_matrix_app.ui.widgets.welcome_widget import WelcomeWidget
from od_matrix_app.ui.widgets.project_browser import ProjectBrowser
from od_matrix_app.ui.widgets.project_dashboard import ProjectDashboard
from od_matrix_app.ui.presenters.main_presenter import MainPresenter
from od_matrix_app.services.integrity_service import IntegrityService, Severity, Action
from od_matrix_app.services.network_service import NetworkService


class MainWindow(QMainWindow):
    """
    Main application window using MVP pattern.
    
    Responsibilities:
    - Display UI components
    - Emit user action signals
    - Respond to presenter commands
    
    Does NOT contain business logic (that's in presenter/services).
    """
    
    # Signals for user actions (emitted to presenter)
    new_project_requested = pyqtSignal()
    open_project_requested = pyqtSignal(int)  # project_id
    close_project_requested = pyqtSignal()
    
    def __init__(self):
        super().__init__()
        
        # Presenter (coordinator between UI and services)
        self.presenter = MainPresenter(self)
        
        # Setup UI components
        self._setup_window()
        self._create_menus()
        self._create_toolbar()
        self._create_dock_widgets()
        self._create_central_widget()
        self._create_status_bar()
        
        # Connect signals
        self._connect_signals()
        
        # Initial state
        self.current_project_id = None
        self.set_welcome_screen()
    
    def _setup_window(self):
        """Configure main window properties."""
        self.setWindowTitle("OD Matrix Estimator - Andalalin Edition")
        self.setGeometry(100, 100, 1200, 800)  # x, y, width, height
        
        # Set Application Icon
        from od_matrix_app.utils import get_resource_path
        
        icon_path = get_resource_path("od_matrix_app/resources/icon.png")
        
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        
        # Set minimum size to prevent too-small window
        self.setMinimumSize(800, 600)
    
    def _create_menus(self):
        """Create menu bar with File, Edit, View, Help menus."""
        menubar = self.menuBar()
        
        # File Menu
        file_menu = menubar.addMenu("&File")
        
        # New Project
        new_action = QAction("&New Project...", self)
        new_action.setShortcut("Ctrl+N")
        new_action.setStatusTip("Create a new project")
        new_action.triggered.connect(self.new_project_requested.emit)
        file_menu.addAction(new_action)
        
        # Open Project
        open_action = QAction("&Open Project...", self)
        open_action.setShortcut("Ctrl+O")
        open_action.setStatusTip("Open an existing project")
        open_action.triggered.connect(self._on_open_project)
        file_menu.addAction(open_action)
        
        file_menu.addSeparator()

        # Import Network (Template)
        import_action = QAction("&Import Network...", self)
        import_action.setShortcut("Ctrl+I")
        import_action.setStatusTip("Import network from Excel template")
        import_action.triggered.connect(self._on_import_network_clicked)
        file_menu.addAction(import_action)

        # Create Template
        create_template_action = QAction("Create &Template...", self)
        create_template_action.setStatusTip("Generate empty network template")
        create_template_action.triggered.connect(self._on_create_template_clicked)
        file_menu.addAction(create_template_action)
        
        file_menu.addSeparator()
        
        # Save Project
        self.save_action = QAction("&Save Project", self)
        self.save_action.setShortcut("Ctrl+S")
        self.save_action.setEnabled(False)  # Disabled until project loaded
        file_menu.addAction(self.save_action)
        
        file_menu.addSeparator()
        
        # Exit
        exit_action = QAction("E&xit", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # File Menu: Export Forecast Results
        file_menu.addSeparator()
        export_action = QAction("Export &Forecast Results...", self)
        export_action.setShortcut("Ctrl+E")
        export_action.setStatusTip("Export forecast results to Excel/PDF/GeoJSON")
        export_action.triggered.connect(self._on_export_forecast_clicked)
        file_menu.addAction(export_action)
        
        # View Menu
        view_menu = menubar.addMenu("&View")
        
        # TODO: Add show/hide actions for dock widgets
        # Will be populated after dock widgets created
        
        # Analysis Menu
        analysis_menu = menubar.addMenu("&Analysis")
        
        # Compare Scenarios
        compare_action = QAction("Compare &Scenarios...", self)
        compare_action.setShortcut("Ctrl+Shift+C")
        compare_action.setStatusTip("Compare two forecast scenarios")
        compare_action.triggered.connect(self._on_compare_scenarios_clicked)
        analysis_menu.addAction(compare_action)
        
        # Help Menu
        help_menu = menubar.addMenu("&Help")
        
        # User Guide
        guide_action = QAction("&User Guide", self)
        guide_action.setShortcut("F1")
        guide_action.setStatusTip("Open User Manual")
        guide_action.triggered.connect(self._show_user_guide)
        help_menu.addAction(guide_action)
        
        help_menu.addSeparator()

        about_action = QAction("&About", self)
        about_action.triggered.connect(self._show_about_dialog)
        help_menu.addAction(about_action)
    
    def _create_toolbar(self):
        """Create main toolbar with common actions."""
        toolbar = QToolBar("Main Toolbar")
        toolbar.setMovable(False)  # Fixed position
        self.addToolBar(toolbar)
        
        # New Project
        new_action = QAction("New", self)
        new_action.setStatusTip("Create new project")
        new_action.triggered.connect(self.new_project_requested.emit)
        toolbar.addAction(new_action)
        
        # Open Project
        open_action = QAction("Open", self)
        open_action.setStatusTip("Open project")
        open_action.triggered.connect(self._on_open_project)
        toolbar.addAction(open_action)
        
        toolbar.addSeparator()
        
        # Calibration (disabled until project loaded)
        self.calibrate_action = QAction("Calibrate", self)
        self.calibrate_action.setEnabled(False)
        toolbar.addAction(self.calibrate_action)
        
        # Validation (disabled until project loaded)
        self.validate_action = QAction("Validate", self)
        self.validate_action.setEnabled(False)
        toolbar.addAction(self.validate_action)
    
    def _create_dock_widgets(self):
        """Create dockable side panels."""
        # Project Browser (left side)
        self.project_dock = QDockWidget("Projects", self)
        self.project_dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea | 
            Qt.DockWidgetArea.RightDockWidgetArea
        )
        
        self.project_browser = ProjectBrowser()
        self.project_dock.setWidget(self.project_browser)
        
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.project_dock)
        
        # Add toggle action to View menu
        # Find View menu (index 1 is View, index 0 is File)
        # Note: self.menuBar().actions() returns list of top-level menus (File, View, Help)
        actions = self.menuBar().actions()
        if len(actions) > 1:
            view_menu = actions[1].menu()
            view_menu.addAction(self.project_dock.toggleViewAction())
    
    def _create_central_widget(self):
        """Create central stacked widget for different views."""
        # Stacked widget allows switching between views
        self.central_stack = QStackedWidget()
        
        # Create views (pages)
        self.welcome_widget = WelcomeWidget()
        self.project_dashboard = ProjectDashboard()
        
        # Add to stack
        self.central_stack.addWidget(self.welcome_widget)
        self.central_stack.addWidget(self.project_dashboard)
        
        # Set as central widget
        self.setCentralWidget(self.central_stack)
    
    def _create_status_bar(self):
        """Create status bar at bottom."""
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        
        # Permanent widgets (right side)
        self.db_status_label = QLabel("Database: Connected")
        self.status_bar.addPermanentWidget(self.db_status_label)
        
        # Temporary messages (left side)
        self.status_bar.showMessage("Ready", 3000)  # 3 seconds
    
    def _connect_signals(self):
        """Connect internal signals."""
        # Project browser signals
        self.project_browser.project_selected.connect(
            self.open_project_requested.emit
        )
        
        # Welcome widget signals - Need to verify if WelcomeWidget has these
        # For now, it's a placeholder, so we might need to update it
        if hasattr(self.welcome_widget, 'new_project_clicked'):
             self.welcome_widget.new_project_clicked.connect(
                self.new_project_requested.emit
            )
        if hasattr(self.welcome_widget, 'open_project_clicked'):
            self.welcome_widget.open_project_clicked.connect(
                self._on_open_project
            )
            
        # Calibration Action
        self.calibrate_action.triggered.connect(self.on_calibrate_clicked)
    
    # ==================== VIEW METHODS (Called by Presenter) ====================
    
    def set_welcome_screen(self):
        """Display welcome screen (no project loaded)."""
        self.central_stack.setCurrentWidget(self.welcome_widget)
        self.setWindowTitle("OD Matrix Estimator - Andalalin Edition")
        
        # Disable project-specific actions
        self.save_action.setEnabled(False)
        self.calibrate_action.setEnabled(False)
        self.validate_action.setEnabled(False)
    
    def set_project_loaded(self, project_name: str):
        """Update UI when project is loaded."""
        self.setWindowTitle(f"OD Matrix Estimator - {project_name}")
        
        # Enable project-specific actions
        self.save_action.setEnabled(True)
        self.calibrate_action.setEnabled(True)
        self.validate_action.setEnabled(True)
        
        self.status_bar.showMessage(f"Loaded project: {project_name}", 5000)

    def show_project_dashboard(self, project_id: int):
        """Switch to project dashboard view."""
        self.current_project_id = project_id
        self.project_dashboard.load_project(project_id)
        self.central_stack.setCurrentWidget(self.project_dashboard)
        
        # Run Health Check
        self._run_integrity_check(project_id)

    def _run_integrity_check(self, project_id: int):
        """Run system invariant checks and prompt for fixes."""
        service = IntegrityService()
        report = service.check_project_health(project_id)
        
        if report.is_healthy:
            return

        # Show Alert
        msg = "System Integrity Status:\n\n"
        has_fixable = False
        fix_action = None
        
        for issue in report.issues:
            msg += f"[{issue.severity.value}] {issue.check_name}: {issue.message}\n"
            if issue.action == Action.FIX_CONNECTORS:
                has_fixable = True
                fix_action = Action.FIX_CONNECTORS
            elif issue.action == Action.REBUILD_CENTROIDS:
                # Currently we don't have a one-click re-builder for centroids exposed in UI easily
                # but we could call ProjectService.add_zones logic if we had the data. 
                # For now, just warn.
                pass

        if has_fixable:
            msg += "\nDo you want to attempt automatic repairs?"
            reply = QMessageBox.warning(
                self, 
                "Integrity Warning", 
                msg, 
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                if fix_action == Action.FIX_CONNECTORS:
                    net_service = NetworkService()
                    count = net_service.ensure_connectors(project_id)
                    QMessageBox.information(self, "Repair Complete", f"Created {count} missing connectors.")
                    # Re-run check?
                    self._run_integrity_check(project_id)
        else:
            # Just show error
            QMessageBox.critical(self, "Integrity Error", msg)
    
    def show_error(self, title: str, message: str):
        """Display error dialog."""
        QMessageBox.critical(self, title, message)
    
    def show_info(self, title: str, message: str):
        """Display information dialog."""
        QMessageBox.information(self, title, message)
    
    # ==================== PRIVATE SLOTS ====================
    
    def _on_open_project(self):
        """Handle open project action (shows project browser if hidden)."""
        if not self.project_dock.isVisible():
            self.project_dock.show()
        
        # TODO: Implement project selection dialog if needed
        self.status_bar.showMessage("Select project from browser", 3000)
    
    
        self.status_bar.showMessage("Select project from browser", 3000)
    
    def _show_user_guide(self):
        """Show User Guide dialog."""
        from od_matrix_app.ui.dialogs.user_guide_dialog import UserGuideDialog
        dialog = UserGuideDialog(self)
        dialog.exec()
    
    def _show_about_dialog(self):
        """Show about dialog."""
        about_text = """
        <h2>OD Matrix Estimator</h2>
        <p>Version 1.0.0</p>
        <p>Aplikasi estimasi matriks Origin-Destination untuk studi Andalalin.</p>
        <p><b>Developed by:</b> Transportation Engineering Lab</p>
        <p><b>Contact:</b> support@odmatrix.com</p>
        """
        QMessageBox.about(self, "About OD Matrix Estimator", about_text)
        
    def on_calibrate_clicked(self):
        """Execute real calibration with progress monitoring."""
        
        # Validation
        if not self.current_project_id:
            QMessageBox.warning(self, "No Project", "Please select a project first.")
            return
        
        # Check prerequisites
        from od_matrix_app.repositories.unit_of_work import UnitOfWork
        
        with UnitOfWork() as uow:
            zones = uow.zones.get_by_project(self.current_project_id)
            networks = uow.network_links.get_by_project(self.current_project_id)
            matrices = uow.cost_matrices.get_by_project(self.current_project_id)
            counts = uow.traffic_counts.get_by_project(self.current_project_id)
            
            if len(zones) < 2:
                QMessageBox.warning(self, "Incomplete Data", "Need at least 2 zones.")
                return
            if len(networks) == 0:
                QMessageBox.warning(self, "Incomplete Data", "Network not imported.")
                return
            # Allow calibration if we have zones, network, and counts. 
            # Cost matrix can be auto-computed (Euclidean) if missing, 
            # as per CalibrationService logic.
            # But Counts are required for validation metrics.
            if len(counts) == 0:
                QMessageBox.warning(self, "Incomplete Data", "Traffic counts not imported (Required for validation).")
                return
        
        # Show calibration dialog
        from od_matrix_app.ui.dialogs.calibration_dialog import CalibrationDialog
        
        dialog = CalibrationDialog(self.current_project_id, parent=self)
        
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # Calibration succeeded
            self.statusBar().showMessage("Calibration completed successfully!", 5000)
            
            # Refresh results display if Dashboard has such method
            # For now just update status
            if hasattr(self.project_dashboard, 'refresh_tabs'):
                self.project_dashboard.refresh_tabs() 
        else:
            self.statusBar().showMessage("Calibration cancelled or closed.", 3000)

    def _on_export_forecast_clicked(self):
        """Handle File -> Export Forecast Results menu action."""
        if not self.current_project_id:
            QMessageBox.warning(self, "No Project", "Please open a project first.")
            return

        from od_matrix_app.repositories.unit_of_work import UnitOfWork
        
        try:
            with UnitOfWork() as uow:
                # Get all scenarios
                scenarios = uow.forecast_scenarios.get_by_project(self.current_project_id)
                
                # Filter for run scenarios (have results)
                runnable_scenarios = []
                for s in scenarios:
                    if uow.forecast_results.get_by_scenario(s.id):
                        runnable_scenarios.append({
                            'id': s.id,
                            'name': s.name,
                            'created_at': s.created_at
                        })
                
                if not runnable_scenarios:
                    QMessageBox.information(
                        self, 
                        "No Scenarios", 
                        "No forecast scenarios have been run yet.\n\nCreate and run a scenario first."
                    )
                    return
                
                # Sort by created_at desc
                runnable_scenarios.sort(key=lambda x: x['created_at'], reverse=True)
                
                # Prepare items
                items = [f"{s['name']}  ({s['created_at'].strftime('%Y-%m-%d %H:%M')})" for s in runnable_scenarios]
                
                selected_text, ok = QInputDialog.getItem(
                    self,
                    "Select Scenario",
                    "Choose a forecast scenario to export:",
                    items,
                    0,
                    False
                )
                
                if ok and selected_text:
                    idx = items.index(selected_text)
                    scenario_id = runnable_scenarios[idx]['id']
                    
                    from od_matrix_app.ui.dialogs.export_dialog import ExportDialog
                    dialog = ExportDialog(scenario_id, self)
                    dialog.exec()
                    
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load scenarios:\n{str(e)}")
            import traceback
            traceback.print_exc()

    def _on_create_template_clicked(self):
        """Handle Create Template action."""
        try:
            filename, _ = QFileDialog.getSaveFileName(
                self,
                "Create Network Template",
                "Network_Template.xlsx",
                "Excel Files (*.xlsx)"
            )
            
            if filename:
                from od_matrix_app.services.template_generator import generate_template
                
                # Ask if user wants example data
                reply = QMessageBox.question(
                    self,
                    "Include Example?",
                    "Do you want to include Magelang example data?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                include_example = (reply == QMessageBox.StandardButton.Yes)
                
                generate_template(filename, include_example=include_example)
                
                QMessageBox.information(
                    self,
                    "Template Created",
                    f"Template saved to:\n{filename}\n\nPlease edit this file and then use 'Import Network'."
                )
                
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to create template:\n{str(e)}")

    def _on_import_network_clicked(self):
        """Handle Import Network action."""
        if not self.current_project_id:
            QMessageBox.warning(self, "No Project", "Please open or create a project first.")
            return

        try:
            filename, _ = QFileDialog.getOpenFileName(
                self,
                "Import Network Template",
                "",
                "Excel Files (*.xlsx)"
            )
            
            if filename:
                # Show loading indicator (optional but good)
                self.statusBar().showMessage("Importing network... please wait...", 0)
                
                from od_matrix_app.services.template_importer import import_template
                
                # Run import (synchronous for now, could be threaded later)
                result = import_template(
                    project_id=self.current_project_id,
                    template_path=filename,
                    validate_first=True
                )
                
                self.statusBar().clearMessage()
                
                if result['success']:
                    s = result['summary']
                    msg = (f"Import Successful!\n\n"
                           f"Nodes: {s['nodes']}\n"
                           f"Links: {s['links']}\n"
                           f"Zones: {s['zones']}\n"
                           f"Connectors: {s['connectors']}\n"
                           f"Traffic Counts: {s['counts']}")
                    QMessageBox.information(self, "Import Complete", msg)
                    
                    # Refresh dashboard if needed
                    if hasattr(self.project_dashboard, 'refresh_tabs'):
                        self.project_dashboard.refresh_tabs()
                else:
                    # Show errors
                    error_msg = "Import Failed:\n\n" + "\n".join(result['errors'][:10])
                    if len(result['errors']) > 10:
                        error_msg += f"\n...and {len(result['errors']) - 10} more errors."
                    QMessageBox.critical(self, "Import/Validation Errors", error_msg)
                    
        except Exception as e:
            self.statusBar().clearMessage()
            QMessageBox.critical(self, "System Error", f"Unexpected error during import:\n{str(e)}")
            import traceback
            traceback.print_exc()

    def _on_compare_scenarios_clicked(self):
        """Open scenario comparison dialog."""
        if not self.current_project_id:
             QMessageBox.warning(self, "No Project", "Please open a project first.")
             return
             
        from od_matrix_app.ui.dialogs.scenario_comparison_dialog import ScenarioComparisonDialog
        dialog = ScenarioComparisonDialog(self.current_project_id, self)
        dialog.exec()

    def closeEvent(self, event):
        """Confirm application exit."""
        reply = QMessageBox.question(
            self,
            "Exit Application",
            "Are you sure you want to exit?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            event.accept()
        else:
            event.ignore()
