"""
Calibration Progress Widget
============================

Step 2: Progress display during calibration.
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QProgressBar, QLabel, QPushButton
from PyQt6.QtCore import Qt


class CalibrationProgressWidget(QWidget):
    """Widget for displaying calibration progress."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        """Setup user interface."""
        layout = QVBoxLayout()

        # Status label
        self.status_label = QLabel("Ready to calibrate...")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_label)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        # Details label (current/total)
        self.details_label = QLabel("")
        self.details_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.details_label.setStyleSheet("color: gray;")
        layout.addWidget(self.details_label)

        # Cancel button
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        layout.addWidget(self.cancel_button)

        layout.addStretch()
        self.setLayout(layout)

    def start_progress(self):
        """Start progress display."""
        self.progress_bar.setValue(0)
        self.cancel_button.setEnabled(True)
        self.status_label.setText("Calibration in progress...")
        self.details_label.setText("Initializing...")

    def update_progress(self, current: int, total: int, message: str):
        """
        Update progress display.

        Args:
            current: Current iteration
            total: Total iterations
            message: Status message
        """
        if total > 0:
            percentage = int((current / total) * 100)
            self.progress_bar.setValue(percentage)

        self.status_label.setText(message)
        self.details_label.setText(f"{current} / {total}")

    def finish_progress(self, success: bool):
        """
        Finish progress display.

        Args:
            success: Whether calibration succeeded
        """
        if success:
            self.progress_bar.setValue(100)
            self.status_label.setText("✓ Calibration complete!")
        else:
            self.status_label.setText("✗ Calibration failed or cancelled")

        self.cancel_button.setEnabled(False)

    def reset(self):
        """Reset to initial state."""
        self.progress_bar.setValue(0)
        self.status_label.setText("Ready to calibrate...")
        self.details_label.setText("")
        self.cancel_button.setEnabled(False)
