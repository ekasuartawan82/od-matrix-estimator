"""
Update Results Widget
=====================

Widget for comparing validation metrics before and after optimization.
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox, QFrame


class UpdateResultsWidget(QWidget):
    """Result comparison dashboard."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()
        self.setVisible(False)  # Hidden until results ready

    def _init_ui(self):
        layout = QVBoxLayout(self)

        group = QGroupBox("4. Result Comparison")
        group_layout = QHBoxLayout()

        # Before Panel
        self.before_panel = self._create_metric_panel("BEFORE (Prior)")
        group_layout.addWidget(self.before_panel["frame"])

        # After Panel
        self.after_panel = self._create_metric_panel("AFTER (Updated)")
        group_layout.addWidget(self.after_panel["frame"])

        group.setLayout(group_layout)
        layout.addWidget(group)

    def _create_metric_panel(self, title):
        """Create a panel for metrics."""
        frame = QFrame()
        frame.setFrameStyle(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(frame)

        lbl_title = QLabel(title)
        lbl_title.setStyleSheet("font-weight: bold; color: #555;")
        layout.addWidget(lbl_title)

        lbl_rmse = QLabel("RMSE: -")
        lbl_r2 = QLabel("R²: -")
        lbl_geh = QLabel("GEH Pass: -")

        layout.addWidget(lbl_rmse)
        layout.addWidget(lbl_r2)
        layout.addWidget(lbl_geh)
        layout.addStretch()

        return {"frame": frame, "rmse": lbl_rmse, "r2": lbl_r2, "geh": lbl_geh}

    def set_result(self, result):
        """Display results from OptimizationResult."""
        self.result = result
        self.setVisible(True)
        
        metrics = result.improvement_metrics
        
        # Helper to get value safely
        def get_val(key, default=0.0):
            return metrics.get(key, default)

        # Before
        # Before
        prior_rmse = get_val('rmse_before')
        prior_geh = get_val('geh_pass_before')
        prior_r2 = get_val('r_squared_before')
        
        self.before_panel["rmse"].setText(f"RMSE: {prior_rmse:.1f}")
        self.before_panel["r2"].setText(f"R²: {prior_r2:.4f}")
        self.before_panel["geh"].setText(f"GEH Pass: {prior_geh:.1f}%")

        # After with improvements
        final_rmse = get_val('rmse_after')
        rmse_impr = get_val('rmse_improvement')
        
        rmse_color = "green" if rmse_impr > 0 else "black"
        self.after_panel["rmse"].setText(
            f"RMSE: {final_rmse:.1f} ({rmse_impr:+.1f}%)"
        )
        self.after_panel["rmse"].setStyleSheet(
            f"color: {rmse_color}; font-weight: bold;"
        )

        final_r2 = get_val('r_squared_after')
        self.after_panel["r2"].setText(f"R²: {final_r2:.4f}")

        final_geh = get_val('geh_pass_after')
        geh_impr = final_geh - prior_geh
        
        geh_color = "green" if geh_impr > 0 else "black"
        self.after_panel["geh"].setText(
            f"GEH Pass: {final_geh:.1f}% ({geh_impr:+.1f} pts)"
        )
        self.after_panel["geh"].setStyleSheet(f"color: {geh_color}; font-weight: bold;")
