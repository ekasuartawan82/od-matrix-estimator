"""
Scenario Comparison Dialog - UI for comparing two forecast scenarios
Enables "Do Nothing" vs "Do Something" impact assessment
"""
import logging
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGroupBox,
    QPushButton, QComboBox, QTableWidget, QTableWidgetItem,
    QLabel, QMessageBox, QTextEdit, QHeaderView, QFileDialog
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont, QColor
from datetime import datetime
import os

logger = logging.getLogger(__name__)


class ComparisonWorker(QThread):
    """Background worker for scenario comparison."""
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    
    def __init__(self, project_id, scenario1_id, scenario2_id):
        super().__init__()
        self.project_id = project_id
        self.scenario1_id = scenario1_id
        self.scenario2_id = scenario2_id
    
    def run(self):
        """Run comparison in background thread."""
        try:
            from od_matrix_app.repositories.unit_of_work import UnitOfWork
            from od_matrix_app.services.comparison_service import ComparisonService
            
            with UnitOfWork() as uow:
                comparison_service = ComparisonService(uow)
                results = comparison_service.compare_scenarios(
                    self.scenario1_id,
                    self.scenario2_id
                )
                
                self.finished.emit(results)
                
        except Exception as e:
            logger.exception("Comparison failed")
            self.error.emit(str(e))


class ScenarioComparisonDialog(QDialog):
    """
    Dialog for comparing two forecast scenarios.
    
    Displays side-by-side metrics and link-level impacts.
    """
    
    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.project = project
        self.comparison_results = None
        
        self.setWindowTitle(f"Perbandingan Skenario - {project.name}")
        self.setMinimumSize(1000, 700)
        
        self._init_ui()
        self._load_scenarios()
    
    def _init_ui(self):
        """Initialize UI components."""
        layout = QVBoxLayout()
        
        # Selection section
        selection_group = self._create_selection_section()
        layout.addWidget(selection_group)
        
        # Results section
        results_group = self._create_results_section()
        layout.addWidget(results_group)
        
        # Buttons
        button_layout = self._create_button_section()
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def _create_selection_section(self):
        """Create scenario selection section."""
        group = QGroupBox("Pilih Skenario untuk Dibandingkan")
        layout = QVBoxLayout()
        
        # Scenario 1 (Do Nothing)
        s1_layout = QHBoxLayout()
        s1_layout.addWidget(QLabel("Skenario 1 (Do Nothing):"))
        self.combo_scenario1 = QComboBox()
        self.combo_scenario1.setMinimumWidth(300)
        s1_layout.addWidget(self.combo_scenario1)
        s1_layout.addStretch()
        layout.addLayout(s1_layout)
        
        # Scenario 2 (Do Something)
        s2_layout = QHBoxLayout()
        s2_layout.addWidget(QLabel("Skenario 2 (Do Something):"))
        self.combo_scenario2 = QComboBox()
        self.combo_scenario2.setMinimumWidth(300)
        s2_layout.addWidget(self.combo_scenario2)
        s2_layout.addStretch()
        layout.addLayout(s2_layout)
        
        # Compare button
        self.btn_compare = QPushButton("🔍 Bandingkan Skenario")
        self.btn_compare.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                padding: 10px;
                font-weight: bold;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
        """)
        self.btn_compare.clicked.connect(self.on_compare)
        layout.addWidget(self.btn_compare)
        
        group.setLayout(layout)
        return group
    
    def _create_results_section(self):
        """Create results display section."""
        group = QGroupBox("Hasil Perbandingan")
        layout = QVBoxLayout()
        
        # Summary text
        self.summary_text = QTextEdit()
        self.summary_text.setReadOnly(True)
        self.summary_text.setMaximumHeight(150)
        self.summary_text.setPlaceholderText(
            "Ringkasan perbandingan akan ditampilkan di sini..."
        )
        layout.addWidget(QLabel("<b>Ringkasan:</b>"))
        layout.addWidget(self.summary_text)
        
        # Global metrics table
        layout.addWidget(QLabel("<b>Metrik Global:</b>"))
        self.global_table = QTableWidget()
        self.global_table.setColumnCount(5)
        self.global_table.setHorizontalHeaderLabels([
            'Metrik', 'Skenario 1', 'Skenario 2', 'Delta', 'Delta %'
        ])
        self.global_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.global_table.setMaximumHeight(200)
        layout.addWidget(self.global_table)
        
        # Link impacts table
        layout.addWidget(QLabel("<b>Dampak Per Ruas (Top 20):</b>"))
        self.links_table = QTableWidget()
        self.links_table.setColumnCount(8)
        self.links_table.setHorizontalHeaderLabels([
            'ID', 'Nama Ruas', 'Volume S1', 'Volume S2', 
            'ΔVolume', 'ΔVolume %', 'ΔV/C', 'LOS Change'
        ])
        self.links_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.links_table)
        
        group.setLayout(layout)
        return group
    
    def _create_button_section(self):
        """Create button section."""
        layout = QHBoxLayout()
        
        self.btn_export = QPushButton("📊 Export ke Excel")
        self.btn_export.setEnabled(False)
        self.btn_export.clicked.connect(self.on_export)
        
        self.btn_close = QPushButton("Tutup")
        self.btn_close.clicked.connect(self.close)
        
        layout.addWidget(self.btn_export)
        layout.addStretch()
        layout.addWidget(self.btn_close)
        
        return layout
    
    def _load_scenarios(self):
        """Load available scenarios from database."""
        from od_matrix_app.repositories.unit_of_work import UnitOfWork
        
        try:
            with UnitOfWork() as uow:
                scenarios = uow.forecast_scenarios.get_by_project(self.project.id)
                
                for scenario in scenarios:
                    # Add to both combo boxes
                    self.combo_scenario1.addItem(scenario.name, scenario.id)
                    self.combo_scenario2.addItem(scenario.name, scenario.id)
                
                logger.info(f"Loaded {len(scenarios)} scenarios")
                
        except Exception as e:
            logger.exception("Failed to load scenarios")
            QMessageBox.critical(
                self,
                "Error",
                f"Gagal memuat skenario:\n{str(e)}"
            )
    
    def on_compare(self):
        """Handle compare button click."""
        # Get selected scenarios
        scenario1_id = self.combo_scenario1.currentData()
        scenario2_id = self.combo_scenario2.currentData()
        
        if not scenario1_id or not scenario2_id:
            QMessageBox.warning(
                self,
                "Peringatan",
                "Pilih dua skenario untuk dibandingkan."
            )
            return
        
        if scenario1_id == scenario2_id:
            QMessageBox.warning(
                self,
                "Peringatan",
                "Pilih dua skenario yang berbeda."
            )
            return
        
        # Disable compare button during processing
        self.btn_compare.setEnabled(False)
        self.btn_compare.setText("⏳ Memproses...")
        
        # Run comparison in background
        self.worker = ComparisonWorker(
            self.project.id,
            scenario1_id,
            scenario2_id
        )
        self.worker.finished.connect(self.on_comparison_complete)
        self.worker.error.connect(self.on_comparison_error)
        self.worker.start()
    
    def on_comparison_complete(self, results):
        """Handle successful comparison."""
        self.comparison_results = results
        
        # Update UI
        self._display_summary(results)
        self._display_global_metrics(results)
        self._display_link_impacts(results)
        
        # Enable export button
        self.btn_export.setEnabled(True)
        
        # Re-enable compare button
        self.btn_compare.setEnabled(True)
        self.btn_compare.setText("🔍 Bandingkan Skenario")
        
        logger.info("Comparison results displayed")
    
    def on_comparison_error(self, error_msg):
        """Handle comparison error."""
        QMessageBox.critical(
            self,
            "Error Perbandingan",
            f"Gagal membandingkan skenario:\n\n{error_msg}"
        )
        
        # Re-enable compare button
        self.btn_compare.setEnabled(True)
        self.btn_compare.setText("🔍 Bandingkan Skenario")
    
    def _display_summary(self, results):
        """Display summary text."""
        summary = results.get('summary', {})
        summary_text = summary.get('text', 'No summary available')
        
        self.summary_text.setText(summary_text)
    
    def _display_global_metrics(self, results):
        """Display global metrics comparison table."""
        s1 = results['scenario1']
        s2 = results['scenario2']
        deltas = results['deltas']
        
        metrics = [
            ('Total Trips', s1['total_trips'], s2['total_trips'], 
             deltas['trips_delta'], deltas['trips_delta_pct']),
            ('Rata-rata V/C', s1['avg_vc'], s2['avg_vc'], 
             deltas['avg_vc_delta'], deltas['avg_vc_delta_pct']),
            ('V/C Maksimum', s1['max_vc'], s2['max_vc'], 
             deltas['max_vc_delta'], deltas['max_vc_delta_pct']),
            ('TSTT (veh-min)', s1['tstt'], s2['tstt'], 
             deltas['tstt_delta'], deltas['tstt_delta_pct']),
            ('Ruas Terkongestsi', s1['congested_links'], s2['congested_links'], 
             deltas['congested_delta'], 0)
        ]
        
        self.global_table.setRowCount(len(metrics))
        
        for row, (name, val1, val2, delta, delta_pct) in enumerate(metrics):
            # Metric name
            self.global_table.setItem(row, 0, QTableWidgetItem(name))
            
            # Scenario 1 value
            if isinstance(val1, float):
                self.global_table.setItem(row, 1, QTableWidgetItem(f"{val1:.2f}"))
            else:
                self.global_table.setItem(row, 1, QTableWidgetItem(str(int(val1))))
            
            # Scenario 2 value
            if isinstance(val2, float):
                self.global_table.setItem(row, 2, QTableWidgetItem(f"{val2:.2f}"))
            else:
                self.global_table.setItem(row, 2, QTableWidgetItem(str(int(val2))))
            
            # Delta
            if isinstance(delta, float):
                delta_str = f"{delta:+.2f}" if abs(delta) < 10 else f"{delta:+.0f}"
            else:
                delta_str = f"{delta:+d}"
            
            delta_item = QTableWidgetItem(delta_str)
            
            # Color code based on delta direction
            if delta > 0:
                delta_item.setForeground(QColor(200, 0, 0))  # Red for increase
            elif delta < 0:
                delta_item.setForeground(QColor(0, 150, 0))  # Green for decrease
            
            self.global_table.setItem(row, 3, delta_item)
            
            # Delta %
            if delta_pct != 0:
                pct_item = QTableWidgetItem(f"{delta_pct:+.1f}%")
                if delta_pct > 0:
                    pct_item.setForeground(QColor(200, 0, 0))
                else:
                    pct_item.setForeground(QColor(0, 150, 0))
                self.global_table.setItem(row, 4, pct_item)
    
    def _display_link_impacts(self, results):
        """Display link-level impacts table."""
        link_comparisons = results['link_comparisons'][:20]  # Top 20
        
        self.links_table.setRowCount(len(link_comparisons))
        
        for row, link in enumerate(link_comparisons):
            # Link ID
            self.links_table.setItem(row, 0, QTableWidgetItem(str(link['link_id'])))
            
            # Link name
            self.links_table.setItem(row, 1, QTableWidgetItem(link['link_name']))
            
            # Volume S1
            self.links_table.setItem(row, 2, QTableWidgetItem(f"{link['volume_s1']:.0f}"))
            
            # Volume S2
            self.links_table.setItem(row, 3, QTableWidgetItem(f"{link['volume_s2']:.0f}"))
            
            # Delta Volume
            delta_vol = link['volume_delta']
            delta_item = QTableWidgetItem(f"{delta_vol:+.0f}")
            if delta_vol > 0:
                delta_item.setForeground(QColor(200, 0, 0))
            self.links_table.setItem(row, 4, delta_item)
            
            # Delta Volume %
            delta_pct = link['volume_delta_pct']
            pct_item = QTableWidgetItem(f"{delta_pct:+.1f}%")
            if delta_pct > 0:
                pct_item.setForeground(QColor(200, 0, 0))
            self.links_table.setItem(row, 5, pct_item)
            
            # Delta V/C
            delta_vc = link['vc_delta']
            vc_item = QTableWidgetItem(f"{delta_vc:+.3f}")
            if delta_vc > 0:
                vc_item.setForeground(QColor(200, 0, 0))
            self.links_table.setItem(row, 6, vc_item)
            
            # LOS Change
            los_change = link['los_change']
            los_item = QTableWidgetItem(los_change)
            if "→" in los_change and los_change != "Stable":
                # Degradation in red
                los_item.setForeground(QColor(200, 0, 0))
                los_item.setFont(QFont("", -1, QFont.Weight.Bold))
            self.links_table.setItem(row, 7, los_item)
    
    def on_export(self):
        """Handle export button click."""
        if not self.comparison_results:
            return
        
        # Ask for save location
        default_filename = (
            f"{self.project.name}_Comparison_"
            f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        )
        
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Export Perbandingan",
            default_filename,
            "Excel Files (*.xlsx)"
        )
        
        if not filename:
            return
        
        if not filename.endswith('.xlsx'):
            filename += '.xlsx'
        
        try:
            from od_matrix_app.repositories.unit_of_work import UnitOfWork
            from od_matrix_app.services.export_service import ExportService
            
            with UnitOfWork() as uow:
                export_service = ExportService(uow)
                
                # Export comparison
                export_service.export_comparison(
                    self.combo_scenario1.currentData(),
                    self.combo_scenario2.currentData(),
                    filename
                )
            
            QMessageBox.information(
                self,
                "Export Berhasil",
                f"Perbandingan telah di-export ke:\n{filename}"
            )
            
            # Ask if user wants to open file
            reply = QMessageBox.question(
                self,
                "Buka File?",
                "Apakah Anda ingin membuka file Excel?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                self._open_file(filename)
            
        except Exception as e:
            logger.exception("Export failed")
            QMessageBox.critical(
                self,
                "Export Error",
                f"Gagal export perbandingan:\n{str(e)}"
            )
    
    def _open_file(self, filepath):
        """Open file with default application."""
        import platform
        import subprocess
        
        try:
            if platform.system() == 'Darwin':  # macOS
                subprocess.call(['open', filepath])
            elif platform.system() == 'Windows':
                os.startfile(filepath)
            else:  # Linux
                subprocess.call(['xdg-open', filepath])
        except Exception as e:
            logger.warning(f"Could not open file: {e}")
