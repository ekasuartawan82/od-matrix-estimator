"""
Widget for editing single approach (kaki simpang) data.
Displays width, lanes, parking, median, gradient inputs with auto-calculation.
"""
from PySide6.QtWidgets import (
    QWidget, QGroupBox, QFormLayout, QLineEdit, QCheckBox, 
    QDoubleSpinBox, QLabel, QPushButton, QHBoxLayout, QVBoxLayout
)
from PySide6.QtCore import Signal


class ApproachWidget(QWidget):
    """Widget for one approach (North/South/East/West)"""
    
    delete_requested = Signal()  # Signal emitted when user clicks delete
    
    def __init__(self, direction: str):
        super().__init__()
        self.direction = direction
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Group box with direction name
        group = QGroupBox(f"Pendekat {self.direction}")
        form = QFormLayout()
        
        # Total width
        self.width_total = QDoubleSpinBox()
        self.width_total.setRange(2.5, 50.0)
        self.width_total.setValue(10.0)
        self.width_total.setSuffix(" m")
        self.width_total.valueChanged.connect(self._update_effective_width)
        
        # Median
        self.median_check = QCheckBox("Ada Median")
        self.median_check.stateChanged.connect(self._toggle_median)
        
        self.median_width = QDoubleSpinBox()
        self.median_width.setRange(0.5, 5.0)
        self.median_width.setValue(2.0)
        self.median_width.setSuffix(" m")
        self.median_width.setEnabled(False)
        self.median_width.valueChanged.connect(self._update_effective_width)
        
        # Parking
        self.parking_check = QCheckBox("Ada Parkir")
        self.parking_check.stateChanged.connect(self._toggle_parking)
        
        self.parking_width = QDoubleSpinBox()
        self.parking_width.setRange(1.5, 3.0)
        self.parking_width.setValue(2.0)
        self.parking_width.setSuffix(" m")
        self.parking_width.setEnabled(False)
        self.parking_width.valueChanged.connect(self._update_effective_width)
        
        # Gradient
        self.gradient = QDoubleSpinBox()
        self.gradient.setRange(-10.0, 10.0)
        self.gradient.setValue(0.0)
        self.gradient.setSuffix(" %")
        self.gradient.setDecimals(1)
        
        # Effective width (computed, read-only)
        self.effective_width_label = QLabel("<b>10.0 m</b>")
        
        # Add to form
        form.addRow("Lebar Total:", self.width_total)
        form.addRow("", self.median_check)
        form.addRow("Lebar Median:", self.median_width)
        form.addRow("", self.parking_check)
        form.addRow("Lebar Parkir:", self.parking_width)
        form.addRow("Kelandaian:", self.gradient)
        form.addRow("Lebar Efektif:", self.effective_width_label)
        
        group.setLayout(form)
        
        # Delete button
        delete_btn = QPushButton("Hapus Pendekat Ini")
        delete_btn.setStyleSheet("background-color: #ffcccc;")
        delete_btn.clicked.connect(self.delete_requested.emit)
        
        layout.addWidget(group)
        layout.addWidget(delete_btn)
    
    def _toggle_median(self, state):
        """Enable/disable median width input based on checkbox"""
        self.median_width.setEnabled(state == 2)  # Qt.Checked = 2
        self._update_effective_width()
    
    def _toggle_parking(self, state):
        """Enable/disable parking width input based on checkbox"""
        self.parking_width.setEnabled(state == 2)
        self._update_effective_width()
    
    def _update_effective_width(self):
        """
        Auto-calculate effective width: Total - Median - Parking
        This is the CRITICAL auto-calculation feature for defense demo.
        """
        total = self.width_total.value()
        median = self.median_width.value() if self.median_check.isChecked() else 0.0
        parking = self.parking_width.value() if self.parking_check.isChecked() else 0.0
        
        effective = total - median - parking
        
        # Update label with color coding
        if effective < 5.0:
            color = "red"  # Warning: very narrow
        elif effective < 8.0:
            color = "orange"  # Caution: narrow
        else:
            color = "green"  # Good
        
        self.effective_width_label.setText(
            f"<b><font color='{color}'>{effective:.1f} m</font></b>"
        )
    
    def get_data(self) -> dict:
        """
        Extract all approach data for saving to database.
        Returns dict matching Approach model structure.
        """
        # Recalculate effective width safely
        total = self.width_total.value()
        median = self.median_width.value() if self.median_check.isChecked() else 0.0
        parking = self.parking_width.value() if self.parking_check.isChecked() else 0.0
        effective = total - median - parking

        return {
            "direction": self.direction,
            "width_total": self.width_total.value(),
            "median": self.median_check.isChecked(),
            "median_width": self.median_width.value() if self.median_check.isChecked() else 0.0,
            "parking": self.parking_check.isChecked(),
            "parking_width": self.parking_width.value() if self.parking_check.isChecked() else 0.0,
            "gradient": self.gradient.value(),
            "width_effective": effective
        }
