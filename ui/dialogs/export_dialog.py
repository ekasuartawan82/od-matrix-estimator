from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
    QPushButton, QCheckBox, QFileDialog, QGroupBox,
    QMessageBox, QProgressBar
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from pathlib import Path
import logging

from od_matrix_app.export.exporters import ExportService
from od_matrix_app.export.exceptions import ExportError

logger = logging.getLogger(__name__)

class ExportWorker(QThread):
    """
    Background worker for executing export operations to prevent UI freezing.
    
    Signals:
        finished: Emitted on completion (success: bool, message: str, files: List[str])
    """
    finished = pyqtSignal(bool, str, list) # success, message, created_files

    def __init__(self, scenario_id: int, output_dir: Path, formats: list):
        super().__init__()
        self.scenario_id = scenario_id
        self.output_dir = output_dir
        self.formats = formats
        self.service = ExportService()

    def run(self):
        created_files = []
        errors = []
        
        try:
            if 'xlsx' in self.formats:
                path = self.service.export_excel(self.scenario_id, self.output_dir)
                created_files.append(str(path))
                
            if 'geojson' in self.formats:
                path = self.service.export_geojson(self.scenario_id, self.output_dir)
                created_files.append(str(path))
                
                
            if 'pdf' in self.formats:
                from od_matrix_app.services.andalalin_report_service import AndalalinReportService
                from od_matrix_app.repositories.unit_of_work import UnitOfWork
                
                # Fetch scenario name for filename
                with UnitOfWork() as uow:
                    scenario = uow.forecast_scenarios.get_by_id(self.scenario_id)
                    s_name = scenario.name.replace(" ", "_").replace("/", "-")
                    
                path = self.output_dir / f"Laporan_Andalalin_{s_name}.pdf"
                
                report_service = AndalalinReportService(UnitOfWork())
                generated_path = report_service.generate_report(self.scenario_id, str(path))
                created_files.append(str(generated_path))
                
            if not created_files and not errors:
                 self.finished.emit(False, "No formats selected", [])
                 return

            self.finished.emit(True, "Export completed successfully", created_files)
            
        except Exception as e:
            logger.exception("Export failed")
            self.finished.emit(False, str(e), created_files)

class ExportDialog(QDialog):
    """
    Dialog for selecting export formats and destination directory.
    Launch via CreateScenarioDialog result view or Main Window menu.
    """
    def __init__(self, scenario_id: int, scenario_name: str, parent=None):
        super().__init__(parent)
        self.scenario_id = scenario_id
        
        self.setWindowTitle(f"Export Scenario: {scenario_name}")
        self.resize(500, 300) # Reasonable size
        
        self.layout = QVBoxLayout(self)
        
        # Formats Group
        self.grp_formats = QGroupBox("Export Formats")
        self.fmt_layout = QVBoxLayout()
        self.chk_excel = QCheckBox("Excel Report (.xlsx)")
        self.chk_excel.setChecked(True)
        self.chk_excel.setToolTip("Includes Metadata, Matrices, Demographics, and Comparison")
        
        self.chk_geojson = QCheckBox("GeoJSON (.geojson)")
        self.chk_geojson.setToolTip("Point features for Zone Centroids with attributes")
        
        self.chk_pdf = QCheckBox("PDF Report (.pdf)")
        self.chk_pdf.setToolTip("Printable summary report")
        
        self.fmt_layout.addWidget(self.chk_excel)
        self.fmt_layout.addWidget(self.chk_geojson)
        self.fmt_layout.addWidget(self.chk_pdf)
        self.grp_formats.setLayout(self.fmt_layout)
        self.layout.addWidget(self.grp_formats)
        
        # Directory Selection
        self.dir_layout = QHBoxLayout()
        self.lbl_dir = QLabel("Output Directory:")
        self.lbl_path = QLabel(str(Path.home() / ".od_matrix_estimator" / "exports"))
        self.lbl_path.setStyleSheet("color: gray; font-style: italic;")
        self.btn_browse = QPushButton("Browse...")
        self.btn_browse.clicked.connect(self._browse_dir)
        
        self.dir_layout.addWidget(self.lbl_dir)
        self.dir_layout.addWidget(self.lbl_path, stretch=1)
        self.dir_layout.addWidget(self.btn_browse)
        self.layout.addLayout(self.dir_layout)
        
        # Progress Bar (Hidden initially)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0) # Indeterminate
        self.progress.setVisible(False)
        self.layout.addWidget(self.progress)
        
        # Buttons
        self.btn_layout = QHBoxLayout()
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_export = QPushButton("Export")
        self.btn_export.setDefault(True)
        self.btn_export.clicked.connect(self._start_export)
        
        self.btn_layout.addStretch()
        self.btn_layout.addWidget(self.btn_cancel)
        self.btn_layout.addWidget(self.btn_export)
        self.layout.addLayout(self.btn_layout)
        
        self.worker = None

    def _browse_dir(self):
        directory = QFileDialog.getExistingDirectory(self, "Select Export Directory", self.lbl_path.text())
        if directory:
            self.lbl_path.setText(directory)

    def _start_export(self):
        output_dir = Path(self.lbl_path.text())
        formats = []
        if self.chk_excel.isChecked(): formats.append('xlsx')
        if self.chk_geojson.isChecked(): formats.append('geojson')
        if self.chk_pdf.isChecked(): formats.append('pdf')
        
        if not formats:
            QMessageBox.warning(self, "Selection Required", "Please select at least one export format.")
            return
            
        # UI State
        self.btn_export.setEnabled(False)
        self.btn_browse.setEnabled(False)
        self.grp_formats.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setRange(0, 0) # Indeterminate mode
        
        # Force UI update
        from PyQt6.QtWidgets import QApplication
        QApplication.processEvents()
        
        created_files = []
        errors = []
        
        # Run Synchronously on Main Thread to avoid MacOS Matplotlib Bus Error
        try:
            from od_matrix_app.export.exporters import ExportService
            service = ExportService()
            
            if 'xlsx' in formats:
                path = service.export_excel(self.scenario_id, output_dir)
                created_files.append(str(path))
                
            if 'geojson' in formats:
                path = service.export_geojson(self.scenario_id, output_dir)
                created_files.append(str(path))
                
            if 'pdf' in formats:
                from od_matrix_app.services.andalalin_report_service import AndalalinReportService
                from od_matrix_app.repositories.unit_of_work import UnitOfWork
                
                 # Fetch scenario name for filename
                with UnitOfWork() as uow:
                    scenario = uow.forecast_scenarios.get_by_id(self.scenario_id)
                    s_name = scenario.name.replace(" ", "_").replace("/", "-")
                    
                path = output_dir / f"Laporan_Andalalin_{s_name}.pdf"
                
                report_service = AndalalinReportService(UnitOfWork())
                generated_path = report_service.generate_report(self.scenario_id, str(path))
                created_files.append(str(generated_path))

            QMessageBox.information(
                self, 
                "Export Complete", 
                f"Successfully exported {len(created_files)} files.\n\nLocation: {output_dir}"
            )
            self.accept()
            
        except Exception as e:
            logger.exception("Export failed")
            QMessageBox.critical(self, "Export Failed", f"Error occurred:\n{str(e)}")
            
        finally:
            self.progress.setVisible(False)
            self.btn_export.setEnabled(True)
            self.btn_browse.setEnabled(True)
            self.grp_formats.setEnabled(True)
