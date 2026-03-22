"""
Assignment Results Table
========================

Table view for assignment results with export functionality.
"""

import logging
import pandas as pd
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTableView,
    QPushButton,
    QHeaderView,
    QFileDialog,
    QMessageBox,
    QLabel,
)
from PyQt6.QtCore import Qt
from od_matrix_app.ui.models.link_volume_table_model import LinkVolumeTableModel
from od_matrix_app.services.assignment_result import AssignmentResult

logger = logging.getLogger(__name__)


class AssignmentResultsTable(QWidget):
    """Widget containing the results table and controls."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.result = None
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Controls
        controls_layout = QHBoxLayout()

        self.lbl_title = QLabel("Link Volumes")
        font = self.lbl_title.font()
        font.setBold(True)
        self.lbl_title.setFont(font)

        self.btn_export = QPushButton("Export to Excel")
        self.btn_export.clicked.connect(self._on_export)
        self.btn_export.setEnabled(False)

        controls_layout.addWidget(self.lbl_title)
        controls_layout.addStretch()
        controls_layout.addWidget(self.btn_export)

        layout.addLayout(controls_layout)

        # Table
        self.table_view = QTableView()
        self.model = LinkVolumeTableModel()
        self.table_view.setModel(self.model)

        # Table styling
        self.table_view.setAlternatingRowColors(True)
        self.table_view.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table_view.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )
        self.table_view.horizontalHeader().setStretchLastSection(True)

        layout.addWidget(self.table_view)

    def set_result(self, result: AssignmentResult):
        """Display results."""
        self.result = result
        self.model.set_result(result)
        self.btn_export.setEnabled(True)
        self.table_view.resizeColumnsToContents()

    def clear(self):
        """Clear results."""
        self.result = None
        self.model.clear()
        self.btn_export.setEnabled(False)

    def _on_export(self):
        """Export current data to Excel."""
        if not self.result:
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Assignment Results",
            f"assignment_results_{self.result.od_matrix_id}.xlsx",
            "Excel Files (*.xlsx);;CSV Files (*.csv)",
        )

        if not file_path:
            return

        try:
            # Prepare data for pandas
            data = []
            for link in self.result.link_comparisons:
                data.append(
                    {
                        "Link ID": link.link_id,
                        "Name": link.link_name,
                        "From Node": link.from_node,
                        "To Node": link.to_node,
                        "Observed Volume": link.observed_volume,
                        "Model Volume": link.model_volume,
                        "Difference": link.difference,
                        "% Error": link.percent_error,
                        "GEH": link.geh_statistic,
                        "Status": link.geh_status,
                    }
                )

            df = pd.DataFrame(data)

            if file_path.endswith(".csv"):
                df.to_csv(file_path, index=False)
            else:
                # Requires openpyxl
                df.to_excel(file_path, index=False, sheet_name="Link Volumes")

            QMessageBox.information(
                self, "Export Successful", f"Saved results to {file_path}"
            )

        except ImportError:
            QMessageBox.warning(
                self, "Export Failed", "Pandas or openpyxl library missing."
            )
        except Exception as e:
            logger.error(f"Export failed: {e}")
            QMessageBox.critical(self, "Export Failed", str(e))
