"""
Calibration Parameters Widget
==============================

Step 1: Parameter selection for calibration.
"""

from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QFormLayout,
    QComboBox,
    QDoubleSpinBox,
    QLabel,
    QGroupBox,
    QRadioButton,
    QButtonGroup,
    QHBoxLayout,
)
from PyQt6.QtCore import Qt


class CalibrationParametersWidget(QWidget):
    """Widget for calibration parameter input."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        """Setup user interface."""
        layout = QVBoxLayout()

        # Impedance Function
        function_group = QGroupBox("Impedance Function")
        function_layout = QFormLayout()

        self.function_combo = QComboBox()
        self.function_combo.addItems(["Exponential", "Power"])
        self.function_combo.currentTextChanged.connect(self._on_function_changed)
        function_layout.addRow("Function:", self.function_combo)

        # Function explanation
        self.function_label = QLabel()
        self.function_label.setWordWrap(True)
        self.function_label.setStyleSheet("color: gray; font-style: italic;")
        function_layout.addRow("", self.function_label)

        function_group.setLayout(function_layout)
        layout.addWidget(function_group)

        # Parameter Range
        param_group = QGroupBox("Parameter Range")
        param_layout = QFormLayout()

        self.param_min = QDoubleSpinBox()
        self.param_min.setRange(0.0001, 10.0)
        self.param_min.setDecimals(4)

        self.param_max = QDoubleSpinBox()
        self.param_max.setRange(0.0001, 10.0)
        self.param_max.setDecimals(4)

        self.param_step = QDoubleSpinBox()
        self.param_step.setRange(0.0001, 1.0)
        self.param_step.setDecimals(4)

        param_layout.addRow("Minimum:", self.param_min)
        param_layout.addRow("Maximum:", self.param_max)
        param_layout.addRow("Step Size:", self.param_step)

        # Default ranges:
        # Exponential (β): 0.01 - 0.30, step 0.01
        # Power (α): 0.5 - 3.0, step 0.1

        param_group.setLayout(param_layout)
        layout.addWidget(param_group)

        # Cost Measure
        cost_group = QGroupBox("Cost Measure")
        cost_layout = QHBoxLayout()

        self.cost_button_group = QButtonGroup()

        self.time_radio = QRadioButton("Travel Time")
        self.time_radio.setChecked(True)
        self.cost_button_group.addButton(self.time_radio, 0)
        cost_layout.addWidget(self.time_radio)

        self.distance_radio = QRadioButton("Distance")
        self.cost_button_group.addButton(self.distance_radio, 1)
        cost_layout.addWidget(self.distance_radio)

        cost_group.setLayout(cost_layout)
        layout.addWidget(cost_group)

        layout.addStretch()
        self.setLayout(layout)

        # Set initial function explanation
        self._on_function_changed(self.function_combo.currentText())

    def _on_function_changed(self, function: str):
        """Update explanation when function changes."""
        if function == "Exponential":
            self.function_label.setText(
                "f(c) = exp(-β × c)\n"
                "Typical β range: 0.01 - 0.30 for Indonesian urban areas"
            )
            self.param_min.setValue(0.01)
            self.param_max.setValue(0.30)
            self.param_step.setValue(0.01)
        else:  # Power
            self.function_label.setText("f(c) = c^(-α)\n" "Typical α range: 0.5 - 3.0")
            self.param_min.setValue(0.5)
            self.param_max.setValue(3.0)
            self.param_step.setValue(0.1)

    def get_parameters(self) -> dict:
        """
        Get current parameter values.

        Returns:
            dict with keys: impedance_function, param_min, param_max,
                           param_step, cost_measure
        """
        return {
            "impedance_function": self.function_combo.currentText().lower(),
            "param_min": self.param_min.value(),
            "param_max": self.param_max.value(),
            "param_step": self.param_step.value(),
            "cost_measure": "time" if self.time_radio.isChecked() else "distance",
        }

    def validate_parameters(self) -> tuple[bool, str]:
        """
        Validate parameter values.

        Returns:
            (is_valid, error_message)
        """
        params = self.get_parameters()

        if params["param_min"] >= params["param_max"]:
            return (False, "Minimum parameter must be less than maximum.")

        if params["param_step"] <= 0:
            return (False, "Parameter step must be positive.")

        if params["param_step"] >= (params["param_max"] - params["param_min"]):
            return (False, "Step size must be smaller than the range.")

        n_iterations = (
            int((params["param_max"] - params["param_min"]) / params["param_step"]) + 1
        )

        if n_iterations > 100:
            return (
                False,
                f"Too many iterations ({n_iterations}). "
                "Reduce range or increase step size.",
            )

        return (True, "")
