"""
Summary Statistics Widget
=========================

Displays aggregate metrics for network assignment.
"""

from PyQt6.QtWidgets import QWidget, QGridLayout, QLabel, QFrame
from PyQt6.QtCore import Qt
from od_matrix_app.services.assignment_result import AssignmentResult


class SummaryStatisticsWidget(QWidget):
    """Widget displaying assignment summary statistics."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QGridLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)

        # Style
        self.setStyleSheet(
            """
            QLabel { font-size: 13px; }
            QLabel.metric-value { font-weight: bold; font-size: 14px; }
            QLabel.metric-label { color: #555; }
        """
        )

        # Create labels
        self.lbl_total_links = self._create_value_label("-")
        self.lbl_counted_links = self._create_value_label("-")
        self.lbl_geh_pass = self._create_value_label("-")
        self.lbl_avg_geh = self._create_value_label("-")
        self.lbl_rmse = self._create_value_label("-")
        self.lbl_r2 = self._create_value_label("-")

        # Add to layout
        # Row 0: Headers
        layout.addWidget(
            QLabel("Network Coverage"), 0, 0, 1, 2, Qt.AlignmentFlag.AlignCenter
        )
        layout.addWidget(self._create_v_line(), 0, 2, 2, 1)
        layout.addWidget(
            QLabel("Calibration Quality"), 0, 3, 1, 4, Qt.AlignmentFlag.AlignCenter
        )

        # Row 1: Metrics
        # Col 0-1: Coverage
        self._add_metric(layout, "Total Links:", self.lbl_total_links, 1, 0)
        self._add_metric(layout, "With Counts:", self.lbl_counted_links, 1, 1)

        # Col 3-6: Quality
        self._add_metric(layout, "GEH < 5:", self.lbl_geh_pass, 1, 3)
        self._add_metric(layout, "Avg GEH:", self.lbl_avg_geh, 1, 4)
        self._add_metric(layout, "RMSE:", self.lbl_rmse, 1, 5)
        self._add_metric(layout, "R²:", self.lbl_r2, 1, 6)

    def _create_value_label(self, text):
        lbl = QLabel(text)
        lbl.setProperty("class", "metric-value")
        return lbl

    def _add_metric(self, layout, label_text, value_widget, row, col):
        """Helper to add metric stack (Label above/beside Value)."""
        # Using a sub-layout for each metric cell
        container = QWidget()
        v_layout = QGridLayout(container)
        v_layout.setContentsMargins(0, 0, 0, 0)

        lbl = QLabel(label_text)
        lbl.setProperty("class", "metric-label")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)

        v_layout.addWidget(value_widget, 0, 0)
        v_layout.addWidget(lbl, 1, 0)

        layout.addWidget(container, row, col)

    def _create_v_line(self):
        line = QFrame()
        line.setFrameShape(QFrame.Shape.VLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        return line

    def update_statistics(self, result: AssignmentResult):
        """Update labels with result data."""
        self.lbl_total_links.setText(str(result.total_links))
        self.lbl_counted_links.setText(str(result.links_with_counts))

        # GEH Pass with color
        geh_pct = result.geh_pass_percentage
        self.lbl_geh_pass.setText(f"{geh_pct:.1f}%")

        # Color code GEH pass
        if geh_pct >= 85:
            color = "green"
        elif geh_pct >= 70:
            color = "#ccaa00"  # dark yellow
        else:
            color = "red"
        self.lbl_geh_pass.setStyleSheet(f"color: {color};")

        self.lbl_avg_geh.setText(f"{result.average_geh:.2f}")
        self.lbl_rmse.setText(f"{result.rmse:.1f}")
        self.lbl_r2.setText(f"{result.r_squared:.3f}")

    def clear(self):
        """Reset to placeholders."""
        for lbl in [
            self.lbl_total_links,
            self.lbl_counted_links,
            self.lbl_geh_pass,
            self.lbl_avg_geh,
            self.lbl_rmse,
            self.lbl_r2,
        ]:
            lbl.setText("-")
            lbl.setStyleSheet("")
