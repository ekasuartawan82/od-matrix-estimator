"""
Add Zone Dialog
===============

Modal dialog for adding new zone to project.
"""

import logging
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QLineEdit,
    QSpinBox,
    QDoubleSpinBox,
    QComboBox,
    QDialogButtonBox,
    QLabel,
    QMessageBox,
    QGroupBox,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from od_matrix_app.services.zone_service import ZoneService, ZoneInfo

logger = logging.getLogger(__name__)


class AddZoneDialog(QDialog):
    """Dialog for adding new zone."""

    def __init__(self, project_id: int, existing_zone_ids: list[int], parent=None):
        """
        Initialize dialog.

        Args:
            project_id: Project to add zone to
            existing_zone_ids: List of existing zone IDs (for validation)
            parent: Parent widget
        """
        super().__init__(parent)
        self.project_id = project_id
        self.existing_zone_ids = existing_zone_ids
        self.zone_service = ZoneService()
        self.created_zone = None

        self.setWindowTitle("Add Zone")
        self.setModal(True)
        self.resize(450, 400)

        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        """Setup user interface."""
        layout = QVBoxLayout()

        # Title
        title = QLabel("Add New Zone")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        layout.addWidget(title)

        # Form
        form_layout = QFormLayout()

        # Zone ID (required, integer)
        self.zone_id_input = QSpinBox()
        self.zone_id_input.setRange(1, 999)
        self.zone_id_input.setValue(self._suggest_next_zone_id())
        form_layout.addRow("Zone ID: *", self.zone_id_input)

        # Zone Name (required)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g., Zone 1 - Residential Area")
        form_layout.addRow("Zone Name: *", self.name_input)

        # Zone Type
        self.type_combo = QComboBox()
        self.type_combo.addItems(["Internal", "External"])
        form_layout.addRow("Zone Type:", self.type_combo)

        layout.addLayout(form_layout)

        # Trip Generation Group
        trip_group = QGroupBox("Trip Generation")
        trip_layout = QFormLayout()

        # Production
        self.production_input = QDoubleSpinBox()
        self.production_input.setRange(0, 999999)
        self.production_input.setDecimals(1)
        self.production_input.setValue(0)
        trip_layout.addRow("Production (trips):", self.production_input)

        # Attraction
        self.attraction_input = QDoubleSpinBox()
        self.attraction_input.setRange(0, 999999)
        self.attraction_input.setDecimals(1)
        self.attraction_input.setValue(0)
        trip_layout.addRow("Attraction (trips):", self.attraction_input)

        trip_group.setLayout(trip_layout)
        layout.addWidget(trip_group)

        # Centroid Group
        centroid_group = QGroupBox("Centroid Coordinates (Optional)")
        centroid_layout = QFormLayout()

        # Centroid X
        self.centroid_x_input = QDoubleSpinBox()
        self.centroid_x_input.setRange(-180, 180)
        self.centroid_x_input.setDecimals(6)
        self.centroid_x_input.setValue(0)
        centroid_layout.addRow("X (Longitude):", self.centroid_x_input)

        # Centroid Y
        self.centroid_y_input = QDoubleSpinBox()
        self.centroid_y_input.setRange(-90, 90)
        self.centroid_y_input.setDecimals(6)
        self.centroid_y_input.setValue(0)
        centroid_layout.addRow("Y (Latitude):", self.centroid_y_input)

        centroid_group.setLayout(centroid_layout)
        layout.addWidget(centroid_group)

        # Required note
        required_note = QLabel("* Required fields")
        required_note.setStyleSheet("color: gray; font-style: italic;")
        layout.addWidget(required_note)

        # Validation label
        self.validation_label = QLabel()
        self.validation_label.setStyleSheet("color: red;")
        self.validation_label.setWordWrap(True)
        self.validation_label.hide()
        layout.addWidget(self.validation_label)

        # Buttons
        self.button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.button_box.button(QDialogButtonBox.StandardButton.Ok).setText("Add Zone")
        layout.addWidget(self.button_box)

        self.setLayout(layout)

    def _suggest_next_zone_id(self) -> int:
        """Suggest next available zone ID."""
        if not self.existing_zone_ids:
            return 1
        return max(self.existing_zone_ids) + 1

    def _connect_signals(self):
        """Connect signals."""
        self.button_box.accepted.connect(self._on_add)
        self.button_box.rejected.connect(self.reject)

    def _validate_inputs(self) -> tuple[bool, str]:
        """Validate inputs."""
        zone_id = self.zone_id_input.value()
        if zone_id in self.existing_zone_ids:
            return (False, f"Zone ID {zone_id} already exists in project.")

        name = self.name_input.text().strip()
        if not name:
            return (False, "Zone name is required.")

        # Production/Attraction enforced by SpinBox range (non-negative)

        return (True, "")

    def _on_add(self):
        """Handle add button click."""
        logger.info("Add zone clicked")

        # Hide validation message first
        self.validation_label.hide()

        # Validate inputs
        is_valid, error = self._validate_inputs()
        if not is_valid:
            self.validation_label.setText(error)
            self.validation_label.show()
            return

        # Get values
        zone_id = self.zone_id_input.value()
        name = self.name_input.text().strip()
        zone_type = self.type_combo.currentText().lower()
        production = self.production_input.value()
        attraction = self.attraction_input.value()
        centroid_x = self.centroid_x_input.value()
        centroid_y = self.centroid_y_input.value()

        try:
            self.created_zone = self.zone_service.add_zone(
                project_id=self.project_id,
                zone_id=zone_id,
                name=name,
                zone_type=zone_type,
                production=production,
                attraction=attraction,
                centroid_x=centroid_x,
                centroid_y=centroid_y,
            )

            logger.info(f"Zone {zone_id} created successfully")
            self.accept()

        except ValueError as e:
            self.validation_label.setText(str(e))
            self.validation_label.show()

        except Exception as e:
            logger.error(f"Failed to add zone: {e}", exc_info=True)
            QMessageBox.critical(self, "Error", f"Failed to add zone: {str(e)}")

    def get_created_zone(self) -> ZoneInfo:
        """Get created zone info."""
        return self.created_zone
