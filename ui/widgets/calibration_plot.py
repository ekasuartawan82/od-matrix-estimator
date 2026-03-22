"""
Calibration Plot Widget
=======================

Real-time matplotlib visualization of calibration curve.
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
from matplotlib.figure import Figure
import numpy as np
import logging

logger = logging.getLogger(__name__)


class CalibrationPlotWidget(QWidget):
    """
    Widget displaying calibration curve with matplotlib.
    
    Updates in real-time as calibration progresses.
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.betas = []
        self.rmses = []
        
        self._setup_ui()
    
    def _setup_ui(self):
        """Create matplotlib canvas."""
        layout = QVBoxLayout()
        
        # Create matplotlib figure
        self.figure = Figure(figsize=(8, 6))
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.ax = self.figure.add_subplot(111)
        
        # Initial plot setup
        self._setup_axes()
        
        layout.addWidget(self.canvas)
        self.setLayout(layout)

    def _setup_axes(self):
        """Setup axis labels and grid."""
        self.ax.set_xlabel('Beta Parameter', fontsize=12)
        self.ax.set_ylabel('RMSE', fontsize=12)
        self.ax.set_title('Calibration Curve', fontsize=14, fontweight='bold')
        self.ax.grid(True, alpha=0.3)
    
    def add_point(self, beta: float, rmse: float):
        """
        Add new calibration point and update plot.
        
        Args:
            beta: Parameter value
            rmse: RMSE for this parameter
        """
        self.betas.append(beta)
        self.rmses.append(rmse)
        
        # Update plot
        self.ax.clear()
        self._setup_axes()
        
        self.ax.plot(self.betas, self.rmses, 'b-o', linewidth=2, markersize=6)
        
        # Mark optimal (minimum RMSE) if we have enough points to guess
        if len(self.rmses) > 0:
            min_idx = np.argmin(self.rmses)
            self.ax.plot(
                self.betas[min_idx],
                self.rmses[min_idx],
                'ro',
                markersize=8,
                label=f'Curr Min: β={self.betas[min_idx]:.3f}'
            )
            self.ax.legend()
        
        # Redraw
        self.canvas.draw()
    
    def clear(self):
        """Clear all data and reset plot."""
        self.betas = []
        self.rmses = []
        self.ax.clear()
        self._setup_axes()
        self.canvas.draw()
    
    def finalize_plot(self, results: dict):
        """
        Finalize plot with complete results.
        
        Args:
            results: Full calibration results dict
        """
        # Extract all values
        if 'tested_values' in results:
            betas = [r['parameter'] for r in results['tested_values']]
            rmses = [r['rmse'] for r in results['tested_values']]
        else:
            betas = self.betas
            rmses = self.rmses
        
        # Clear and replot with final styling
        self.ax.clear()
        self._setup_axes()
        self.ax.plot(betas, rmses, 'b-o', linewidth=2, markersize=6, alpha=0.7)
        
        # Mark optimal
        optimal_beta = results.get('optimal_parameter')
        optimal_rmse = results.get('optimal_rmse')
        
        if optimal_beta is not None and optimal_rmse is not None:
            self.ax.plot(
                optimal_beta,
                optimal_rmse,
                'ro',
                markersize=15,
                label=f'Optimal: β={optimal_beta:.4f}, RMSE={optimal_rmse:.1f}'
            )
            self.ax.legend(fontsize=10)
        
        self.ax.set_title('Calibration Results: Final', fontsize=14, fontweight='bold')
        self.canvas.draw()
