"""
Update Parameters Widget
========================

Widget for configuring Maximum Entropy optimization parameters.
"""

from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QGroupBox,
    QSpinBox,
    QDoubleSpinBox,
    QLabel,
    QFormLayout,
    QFormLayout,
    QPushButton,
    QComboBox,
    QCheckBox,
)


class UpdateParametersWidget(QWidget):
    """Configuration parameters for matrix update."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        group = QGroupBox("2. Parameters (Advanced)")
        group.setCheckable(True)
        group.setChecked(False)  # Collapsed by default

        form_layout = QFormLayout()

        # Max Iterations
        self.spin_max_iter = QSpinBox()
        self.spin_max_iter.setRange(10, 5000)
        self.spin_max_iter.setValue(100)
        self.spin_max_iter.setSingleStep(50)
        # Assignment Method
        self.combo_method = QComboBox()
        self.combo_method.addItems(["All-or-Nothing (Fast)", "User Equilibrium (Accurate)"])
        self.combo_method.currentIndexChanged.connect(self._toggle_ue_options)
        form_layout.addRow("Assignment Method:", self.combo_method)

        # UE Options Group
        self.ue_group = QWidget()
        ue_layout = QFormLayout(self.ue_group)
        ue_layout.setContentsMargins(0,0,0,0)
        
        # Peak Hour Scaling
        self.chk_peak = QCheckBox("Scale to Peak Hour")
        self.chk_peak.setChecked(True)
        self.spin_peak = QDoubleSpinBox()
        self.spin_peak.setRange(0.01, 1.0)
        self.spin_peak.setValue(0.10)
        self.spin_peak.setSingleStep(0.01)
        ue_layout.addRow(self.chk_peak, self.spin_peak)

        # MSA
        self.chk_msa = QCheckBox("Use MSA Smoothing")
        self.chk_msa.setToolTip("Use Method of Successive Averages for stability")
        ue_layout.addRow("", self.chk_msa)
        
        form_layout.addRow(self.ue_group)
        self.ue_group.hide() # Default AoN

        # Max Iterations (SpinBox initialized above)


        # Learning Rate
        self.spin_lr = QDoubleSpinBox()
        self.spin_lr.setRange(0.0001, 1.0)
        self.spin_lr.setValue(0.1)
        self.spin_lr.setSingleStep(0.01)
        self.spin_lr.setDecimals(4)
        form_layout.addRow("Learning Rate:", self.spin_lr)

        # Tolerance
        self.spin_tol = QDoubleSpinBox()
        self.spin_tol.setRange(0.0001, 10.0)
        self.spin_tol.setValue(0.01)
        self.spin_tol.setSingleStep(0.01)
        form_layout.addRow("Tolerance (RMSE):", self.spin_tol)

        # Reset Button
        self.btn_reset = QPushButton("Reset to Defaults")
        self.btn_reset.clicked.connect(self._reset_defaults)
        form_layout.addRow("", self.btn_reset)

        group.setLayout(form_layout)
        layout.addWidget(group)

    def _toggle_ue_options(self, index):
        is_ue = index == 1
        self.ue_group.setVisible(is_ue)
        # Default defaults based on method
        if is_ue:
            self.spin_lr.setValue(0.000001) # 1e-6 stable
            self.chk_msa.setChecked(False) # Default OFF as verified
        else:
            self.spin_lr.setValue(0.1)

    def _reset_defaults(self):
        """Reset parameter values."""
        self.spin_max_iter.setValue(100)
        self.combo_method.setCurrentIndex(0) # AoN
        self._toggle_ue_options(0)
        self.spin_tol.setValue(0.01)

    def get_parameters(self) -> dict:
        """Return parameter dictionary."""
        method = 'ue' if self.combo_method.currentIndex() == 1 else 'aon'
        peak_factor = None
        if method == 'ue' and self.chk_peak.isChecked():
            peak_factor = self.spin_peak.value()
            
        return {
            "max_iterations": self.spin_max_iter.value(),
            "learning_rate": self.spin_lr.value(),
            "tolerance": self.spin_tol.value(),
            "assignment_method": method,
            "peak_hour_factor": peak_factor,
            "use_msa": self.chk_msa.isChecked()
        }
