"""
Convergence Chart Widget
========================

Real-time plotting of optimization convergence using Matplotlib.
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
import matplotlib.pyplot as plt

# Ensure using a scalable backend if not set, though qt5agg handles binding
# plt.style.use('seaborn') # Optional: use a style if available


class ConvergenceChartWidget(QWidget):
    """Matplotlib chart showing RMSE vs iteration."""

    def __init__(self, parent=None):
        super().__init__(parent)

        # Create matplotlib figure
        self.figure = Figure(figsize=(6, 3), dpi=100)
        self.figure.patch.set_facecolor("#f0f0f0")  # Match default dialog bg roughly

        self.canvas = FigureCanvasQTAgg(self.figure)
        self.ax = self.figure.add_subplot(111)

        # Initialize plot styling
        self.ax.set_xlabel("Iteration")
        self.ax.set_ylabel("RMSE")
        self.ax.set_title("Convergence Curve")
        self.ax.grid(True, alpha=0.3)

        # Data storage
        self.iterations = []
        self.rmse_values = []
        (self.line,) = self.ax.plot([], [], "b-", linewidth=2)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.canvas)

    def add_iteration(self, iteration: int, rmse: float):
        """Add new data point (thread-safe via signal)."""
        self.iterations.append(iteration)
        self.rmse_values.append(rmse)

        # Update plot data
        self.line.set_data(self.iterations, self.rmse_values)

        # Rescale view
        self.ax.relim()
        self.ax.autoscale_view()

        # Redraw
        self.canvas.draw()

    def clear(self):
        """Reset for new optimization run."""
        self.iterations = []
        self.rmse_values = []
        self.line.set_data([], [])
        self.ax.relim()
        self.ax.autoscale_view()
        self.canvas.draw()
