"""
Project Creation Dialog
=======================

Modal dialog for creating new projects.
"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLineEdit, QSpinBox, QComboBox, QTextEdit,
    QPushButton, QMessageBox
)
from PyQt6.QtCore import pyqtSignal

from od_matrix_app.services.project_service import ProjectService


class ProjectDialog(QDialog):
    """
    Dialog for creating new projects.
    
    Signals:
        project_created: Emitted with project_id when project successfully created
    """
    
    project_created = pyqtSignal(int)  # project_id
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.setWindowTitle("New Project")
        self.setModal(True)  # Block interaction with parent
        self.setMinimumWidth(500)
        
        self.project_service = ProjectService()
        self.created_project_id = None
        
        self._setup_ui()
    
    def _setup_ui(self):
        """Create dialog UI."""
        layout = QVBoxLayout()
        
        # Form section
        form_layout = QFormLayout()
        
        # Project Name
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g., Magelang Residential Development")
        form_layout.addRow("Project Name:", self.name_input)
        
        # Location
        self.location_input = QLineEdit()
        self.location_input.setPlaceholderText("e.g., Magelang, Jawa Tengah")
        form_layout.addRow("Location:", self.location_input)
        
        # Analysis Year
        self.year_input = QSpinBox()
        self.year_input.setRange(2020, 2050)
        self.year_input.setValue(2024)
        form_layout.addRow("Analysis Year:", self.year_input)
        
        # Project Type
        self.type_combo = QComboBox()
        self.type_combo.addItems([
            "residential",
            "commercial",
            "mixed-use",
            "industrial",
            "infrastructure"
        ])
        form_layout.addRow("Project Type:", self.type_combo)
        
        # Description (optional)
        self.description_input = QTextEdit()
        self.description_input.setPlaceholderText("Optional description...")
        self.description_input.setMaximumHeight(100)
        form_layout.addRow("Description:", self.description_input)
        
        layout.addLayout(form_layout)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        ok_button = QPushButton("OK")
        ok_button.clicked.connect(self._on_ok_clicked)
        ok_button.setDefault(True)  # Enter key triggers this
        button_layout.addWidget(ok_button)
        
        cancel_button = QPushButton("Cancel")
        cancel_button.clicked.connect(self.reject)
        button_layout.addWidget(cancel_button)
        
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def _on_ok_clicked(self):
        """Handle OK button - validate and create project."""
        # Extract input values
        name = self.name_input.text().strip()
        location = self.location_input.text().strip()
        year = self.year_input.value()
        project_type = self.type_combo.currentText()
        description = self.description_input.toPlainText().strip()
        
        # Validate inputs (client-side validation)
        if not name:
            QMessageBox.warning(self, "Validation Error", "Project Name is required.")
            return
            
        if not location:
            QMessageBox.warning(self, "Validation Error", "Location is required.")
            return
        
        # Call service to create project
        try:
            # Note: passing description as kwarg, assuming service/model can handle it or ignores it gracefully
            project = self.project_service.create_project(
                name=name,
                location=location,
                analysis_year=year,
                project_type=project_type,
                description=description
            )
            
            self.created_project_id = project.id
            self.project_created.emit(project.id)
            
            QMessageBox.information(self, "Success", f"Project '{project.name}' created successfully!")
            self.accept()
            
        except ValueError as e:
            QMessageBox.warning(self, "Validation Error", str(e))
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to create project: {str(e)}")
    
    def get_project_data(self) -> dict:
        """
        Get entered project data.
        
        Used by presenter if dialog management done externally.
        
        Returns:
            Dict with project fields
        """
        return {
            'name': self.name_input.text().strip(),
            'location': self.location_input.text().strip(),
            'analysis_year': self.year_input.value(),
            'project_type': self.type_combo.currentText(),
            'description': self.description_input.toPlainText().strip()
        }
