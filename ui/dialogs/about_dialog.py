from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QHBoxLayout,
    QFrame,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont


class AboutDialog(QDialog):
    """Professional About Dialog."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About OD Matrix Estimator")
        self.resize(500, 300)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(30, 30, 30, 30)

        # Header / Title
        title_font = QFont()
        title_font.setPointSize(24)
        title_font.setBold(True)

        lbl_title = QLabel("ODMatrix Estimator")
        lbl_title.setFont(title_font)
        lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl_title)

        # Version
        lbl_version = QLabel("Version 1.0.0 (Phase 3 Complete)")
        lbl_version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl_version)

        # Separator
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(line)

        # Description
        desc_text = (
            "Professional OD Matrix Estimation for Transportation Planning\n\n"
            "Features:\n"
            "• Gravity Model Calibration\n"
            "• Network Assignment (All-or-Nothing)\n"
            "• Maximum Entropy Matrix Updating\n"
            "• Database Persistence & Reporting"
        )
        lbl_desc = QLabel(desc_text)
        lbl_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl_desc)

        layout.addStretch()

        # Footer
        footer_layout = QHBoxLayout()
        lbl_credits = QLabel("© 2025 Eka Suartawan | License: MIT")
        lbl_credits.setStyleSheet("color: #666;")
        footer_layout.addWidget(lbl_credits)

        footer_layout.addStretch()

        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.accept)
        footer_layout.addWidget(btn_close)

        layout.addLayout(footer_layout)
