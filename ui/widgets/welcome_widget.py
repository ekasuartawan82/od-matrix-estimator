"""
Welcome Screen Widget
=====================

Displayed when no project is loaded.
Provides quick actions and getting started information.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QPushButton, QFrame
)
from PyQt6.QtCore import pyqtSignal, Qt


class WelcomeWidget(QWidget):
    """
    Welcome screen with quick actions.
    
    Signals:
        new_project_clicked: User wants to create new project
        open_project_clicked: User wants to open existing project
    """
    
    new_project_clicked = pyqtSignal()
    open_project_clicked = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
    
    def _setup_ui(self):
        """Create welcome screen UI."""
        layout = QVBoxLayout()
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Title
        title = QLabel("<h1>Welcome to OD Matrix Estimator</h1>")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        
        # Subtitle
        subtitle = QLabel(
            "<p>Professional OD Matrix Estimation for Andalalin Studies</p>"
        )
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)
        
        # Spacer
        layout.addSpacing(40)
        
        # Quick actions frame
        actions_frame = QFrame()
        actions_frame.setFrameStyle(QFrame.Shape.StyledPanel)
        actions_layout = QVBoxLayout()
        
        actions_title = QLabel("<b>Quick Actions</b>")
        actions_layout.addWidget(actions_title)
        
        # New Project button
        new_btn = QPushButton("Create New Project")
        new_btn.setMinimumHeight(40)
        new_btn.clicked.connect(self.new_project_clicked.emit)
        actions_layout.addWidget(new_btn)
        
        # Open Project button
        open_btn = QPushButton("Open Existing Project")
        open_btn.setMinimumHeight(40)
        open_btn.clicked.connect(self.open_project_clicked.emit)
        actions_layout.addWidget(open_btn)
        
        actions_frame.setLayout(actions_layout)
        layout.addWidget(actions_frame)
        
        # Spacer
        layout.addSpacing(40)
        
        # Getting started info
        info = QLabel(
            "<p><b>Getting Started:</b></p>"
            "<ol>"
            "<li>Create a new project or open an existing one</li>"
            "<li>Define zones and load traffic count data</li>"
            "<li>Run calibration to find optimal parameters</li>"
            "<li>Validate results against observed counts</li>"
            "<li>Generate reports and export matrices</li>"
            "</ol>"
        )
        info.setWordWrap(True)
        info.setMaximumWidth(500)
        layout.addWidget(info)
        
        self.setLayout(layout)
