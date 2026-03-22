from PyQt6.QtWidgets import QWidget, QVBoxLayout, QGridLayout, QLabel, QFrame
from PyQt6.QtCore import Qt

class SummaryStatsWidget(QWidget):
    """
    Displays assignment validation statistics.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Quality Tier Banner
        self.tier_frame = QFrame()
        self.tier_frame.setFrameShape(QFrame.Shape.StyledPanel)
        tier_layout = QVBoxLayout(self.tier_frame)
        self.tier_label = QLabel("Run assignment to see quality tier")
        self.tier_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tier_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        tier_layout.addWidget(self.tier_label)
        layout.addWidget(self.tier_frame)
        
        # Metrics Grid
        grid = QGridLayout()
        
        self.rmse_label = self._create_metric_label("RMSE", "-")
        self.r2_label = self._create_metric_label("R²", "-")
        self.geh_pass_label = self._create_metric_label("GEH % < 5", "-")
        self.trips_label = self._create_metric_label("Total Trips", "-")
        
        grid.addWidget(QLabel("RMSE:"), 0, 0)
        grid.addWidget(self.rmse_label, 0, 1)
        
        grid.addWidget(QLabel("R²:"), 0, 2)
        grid.addWidget(self.r2_label, 0, 3)
        
        grid.addWidget(QLabel("GEH Pass:"), 1, 0)
        grid.addWidget(self.geh_pass_label, 1, 1)
        
        grid.addWidget(QLabel("Total Trips:"), 1, 2)
        grid.addWidget(self.trips_label, 1, 3)
        
        layout.addLayout(grid)
        layout.addStretch()
        
    def _create_metric_label(self, title, value):
        lbl = QLabel(value)
        lbl.setStyleSheet("font-weight: bold;")
        return lbl
        
    def update_stats(self, results):
        """Update metrics from result dictionary."""
        stats = results.get('stats')
        tier = results.get('quality_tier', 4)
        
        if stats:
            self.rmse_label.setText(f"{stats.rmse:.2f}")
            self.r2_label.setText(f"{stats.r_squared:.4f}")
            self.geh_pass_label.setText(f"{stats.geh_pass_rate:.1f}%")
        
        trips = results.get('total_trips')
        if trips:
            self.trips_label.setText(f"{trips:,.0f}")
            
        # Update Tier
        tiers = {
            1: ("Excellent - Professional Grade", "#4CAF50"), # Green
            2: ("Good - Acceptable", "#8BC34A"), # Light Green
            3: ("Acceptable - Use Caution", "#FFC107"), # Amber
            4: ("Poor - Not Recommended", "#F44336") # Red
        }
        text, color = tiers.get(tier, ("Unknown", "#9E9E9E"))
        self.tier_label.setText(text)
        self.tier_frame.setStyleSheet(f"background-color: {color}; color: white; border-radius: 5px;")
