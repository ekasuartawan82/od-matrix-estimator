"""
Calibration Results Widget
===========================

Step 3: Display calibration results and curve.
"""

import numpy as np
import logging
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QFormLayout,
    QLabel,
    QGroupBox,
    QPushButton,
)
from PyQt6.QtCore import Qt, pyqtSignal

# Matplotlib integration
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from od_matrix_app.services.calibration_result import CalibrationResult

logger = logging.getLogger(__name__)


class CalibrationResultsWidget(QWidget):
    """Widget for displaying calibration results."""

    # Signal when user clicks Save
    save_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_result = None
        self._setup_ui()

    def _setup_ui(self):
        """Setup user interface."""
        layout = QVBoxLayout()

        # Metrics group
        metrics_group = QGroupBox("Optimal Parameters")
        metrics_layout = QFormLayout()

        self.parameter_label = QLabel()
        metrics_layout.addRow("Parameter:", self.parameter_label)

        self.rmse_label = QLabel()
        metrics_layout.addRow("RMSE:", self.rmse_label)

        self.r2_label = QLabel()
        metrics_layout.addRow("R²:", self.r2_label)

        self.geh_label = QLabel()
        metrics_layout.addRow("GEH Pass %:", self.geh_label)

        metrics_group.setLayout(metrics_layout)
        layout.addWidget(metrics_group)

        # Calibration curve chart
        chart_group = QGroupBox("Calibration Curve")
        chart_layout = QVBoxLayout()

        # Create matplotlib figure
        self.figure = Figure(figsize=(6, 4))
        self.canvas = FigureCanvasQTAgg(self.figure)
        chart_layout.addWidget(self.canvas)

        chart_group.setLayout(chart_layout)
        layout.addWidget(chart_group)

        # Save button
        self.save_button = QPushButton("💾 Save Results to Database")
        self.save_button.clicked.connect(self.save_requested.emit)
        self.save_button.setEnabled(False)
        layout.addWidget(self.save_button)

        self.setLayout(layout)

    def display_result(self, result: CalibrationResult):
        """
        Display calibration result.

        Args:
            result: CalibrationResult to display
        """
        self.current_result = result

        # Update metric labels
        self.parameter_label.setText(f"{result.optimal_parameter:.4f}")
        self.rmse_label.setText(f"{result.optimal_rmse:.2f}")
        self.r2_label.setText(f"{result.optimal_r_squared:.4f}")
        self.geh_label.setText(f"{result.optimal_geh_pass:.1f}%")

        # Plot calibration curve
        self._plot_calibration_curve(result)

        # Enable save button
        self.save_button.setEnabled(True)

    def _plot_calibration_curve(self, result: CalibrationResult):
        """
        Plot calibration curve (parameter vs RMSE).

        Args:
            result: CalibrationResult with test points
        """
        # Clear previous plot
        self.figure.clear()
        ax = self.figure.add_subplot(111)

        # Get data from result
        parameters = result.get_parameters()
        rmse_values = result.get_rmse_values()
        optimal_idx = result.get_optimal_index()

        # Plot curve
        ax.plot(parameters, rmse_values, "b-o", label="RMSE")

        # Highlight optimal point
        if optimal_idx != -1:
            ax.plot(
                parameters[optimal_idx],
                rmse_values[optimal_idx],
                "r*",
                markersize=15,
                label=f"Optimal ({result.optimal_parameter:.3f})",
            )

        # Labels and formatting
        if result.impedance_function == "exponential":
            ax.set_xlabel("β (Beta)")
        else:
            ax.set_xlabel("α (Alpha)")

        ax.set_ylabel("RMSE")
        ax.set_title("Calibration Curve")
        ax.legend()
        ax.grid(True, alpha=0.3)

        # Redraw canvas
        try:
            self.canvas.draw()
            # self.canvas.flush_events() # Sometimes needed
        except Exception as e:
            logger.error(f"Failed to draw plot: {e}")

    def clear(self):
        """Clear displayed results."""
        self.current_result = None
        self.parameter_label.setText("")
        self.rmse_label.setText("")
        self.r2_label.setText("")
        self.geh_label.setText("")
        self.figure.clear()
        self.canvas.draw()
        self.save_button.setEnabled(False)
