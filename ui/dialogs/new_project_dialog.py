"""
New Project Dialog
==================

Modal dialog for creating new projects.
"""

import logging
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QLineEdit,
    QSpinBox,
    QComboBox,
    QTextEdit,
    QDialogButtonBox,
    QLabel,
    QMessageBox,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from od_matrix_app.services.project_service import ProjectService

logger = logging.getLogger(__name__)


class NewProjectDialog(QDialog):
    """
    Dialog for creating new project.

    Returns project_id on successful creation (via accepted signal).
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.project_service = ProjectService()
        self.created_project_id = None

        self.setWindowTitle("New Project")
        self.setModal(True)
        self.resize(500, 400)

        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        """Setup user interface."""
        layout = QVBoxLayout()

        # Title
        title = QLabel("Create New Project")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        layout.addWidget(title)

        # Form
        form_layout = QFormLayout()

        # Project Name (required)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g., Magelang Residential Study")
        form_layout.addRow("Project Name: *", self.name_input)

        # Location (required)
        self.location_input = QLineEdit()
        self.location_input.setPlaceholderText("e.g., Magelang, Jawa Tengah")
        form_layout.addRow("Location: *", self.location_input)

        # Analysis Year (required)
        self.year_input = QSpinBox()
        self.year_input.setRange(2020, 2050)
        self.year_input.setValue(2024)  # Default to current year
        form_layout.addRow("Analysis Year: *", self.year_input)

        # Project Type (optional)
        self.type_combo = QComboBox()
        self.type_combo.addItems(
            [
                "-- Select Type --",
                "Residential",
                "Commercial",
                "Mixed-Use",
                "Industrial",
                "Educational",
                "Healthcare",
                "Transportation Hub",
                "Other",
            ]
        )
        form_layout.addRow("Project Type:", self.type_combo)

        # Description (optional)
        self.description_input = QTextEdit()
        self.description_input.setPlaceholderText(
            "Optional project description or notes..."
        )
        self.description_input.setMaximumHeight(100)
        form_layout.addRow("Description:", self.description_input)

        layout.addLayout(form_layout)

        # Required fields note
        required_note = QLabel("* Required fields")
        required_note.setStyleSheet("color: gray; font-style: italic;")
        layout.addWidget(required_note)

        # Validation message (initially hidden)
        self.validation_label = QLabel()
        self.validation_label.setStyleSheet("color: red;")
        self.validation_label.setWordWrap(True)
        self.validation_label.hide()
        layout.addWidget(self.validation_label)

        # Buttons
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        # Change OK button text to "Create"
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setText(
            "Create Project"
        )
        layout.addWidget(self.button_box)

        self.setLayout(layout)

    def _connect_signals(self):
        """Connect signals to slots."""
        self.button_box.accepted.connect(self._on_create)
        self.button_box.rejected.connect(self.reject)

    def _validate_inputs(self) -> tuple[bool, str]:
        """
        Validate form inputs.

        Returns:
            Tuple of (is_valid, error_message)
        """
        name = self.name_input.text().strip()
        if not name:
            return (False, "Project name is required.")

        location = self.location_input.text().strip()
        if not location:
            return (False, "Location is required.")

        return (True, "")

    def _on_create(self):
        """Handle create button click."""
        logger.info("Create project button clicked")

        # Hide validation message first (clear previous errors)
        self.validation_label.hide()

        # Validate inputs
        is_valid, error_msg = self._validate_inputs()
        if not is_valid:
            self.validation_label.setText(error_msg)
            self.validation_label.show()
            return

        # Get values
        name = self.name_input.text().strip()
        location = self.location_input.text().strip()
        year = self.year_input.value()

        # Get type (optional)
        type_index = self.type_combo.currentIndex()
        project_type = None
        if type_index > 0:  # Not "-- Select Type --"
            project_type = self.type_combo.currentText().lower()

        # Get description (optional)
        description = self.description_input.toPlainText().strip()
        if not description:
            description = None

        # Create project via service
        try:
            # Note: ProjectService.create_project currently does not accept description
            # Based on Part 1 implementation and tests, we didn't update create_project signature
            # But the user instructions assume we can pass it or it's ignored for now.
            # I will pass it as kwargs as create_project supports **kwargs

            project = self.project_service.create_project(
                name=name,
                location=location,
                analysis_year=year,
                project_type=project_type,
                description=description,
            )

            self.created_project_id = project.id
            logger.info(f"Project created with ID: {project.id}")
            self.accept()

        except ValueError as e:
            # Duplicate name or other business logic error
            self.validation_label.setText(str(e))
            self.validation_label.show()

        except Exception as e:
            logger.error(f"Failed to create project: {e}", exc_info=True)
            QMessageBox.critical(self, "Error", f"Failed to create project: {str(e)}")

    def get_created_project_id(self) -> int:
        """
        Get ID of created project.

        Returns:
            Project ID if created, None otherwise
        """
        return self.created_project_id
