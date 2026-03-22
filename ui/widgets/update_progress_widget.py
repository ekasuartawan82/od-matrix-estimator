"""
Update Progress Widget
======================

Widget to display optimization progress and live convergence.
"""

from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QProgressBar,
    QLabel,
    QGroupBox,
)
from od_matrix_app.ui.widgets.convergence_chart_widget import ConvergenceChartWidget


class UpdateProgressWidget(QWidget):
    """Progress monitoring dashboard."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        # 3. Progress Tracking Group
        group = QGroupBox("3. Progress")
        group_layout = QVBoxLayout()

        # Iteration Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(True)
        group_layout.addWidget(self.progress_bar)

        self.lbl_status = QLabel("Ready")
        group_layout.addWidget(self.lbl_status)

        # Metrics Display
        metrics_layout = QHBoxLayout()
        self.lbl_rmse = QLabel("RMSE: -")
        self.lbl_geh = QLabel("GEH Pass: -")

        # Styling metrics
        self.lbl_rmse.setStyleSheet("font-weight: bold; font-size: 13px;")
        self.lbl_geh.setStyleSheet("font-weight: bold; font-size: 13px;")

        metrics_layout.addWidget(self.lbl_rmse)
        metrics_layout.addStretch()
        metrics_layout.addWidget(self.lbl_geh)
        group_layout.addLayout(metrics_layout)

        # Chart
        self.chart = ConvergenceChartWidget()
        self.chart.setMinimumHeight(200)
        group_layout.addWidget(self.chart)

        group.setLayout(group_layout)
        layout.addWidget(group)

    def reset(self, max_iterations: int):
        """Reset for new run."""
        self.progress_bar.setRange(0, max_iterations)
        self.progress_bar.setValue(0)
        self.lbl_status.setText("Starting optimization...")
        self.lbl_rmse.setText("RMSE: -")
        self.lbl_geh.setText("GEH Pass: -")
        self.chart.clear()

    def update_progress(self, iteration: int, metrics: dict):
        """Update metrics and chart."""
        self.progress_bar.setValue(iteration)

        rmse = metrics.get("rmse", 0)
        geh = metrics.get("geh_pass", 0)

        self.lbl_rmse.setText(f"RMSE: {rmse:.1f}")
        self.lbl_geh.setText(f"GEH Pass: {geh:.1f}%")
        self.lbl_status.setText(f"Iteration {iteration}...")

        self.chart.add_iteration(iteration, rmse)

    def finalize(self, result):
        """Show final status."""
        self.lbl_status.setText(f"Done. Status: {result.convergence_reason}")
        self.progress_bar.setValue(result.final_iteration)
