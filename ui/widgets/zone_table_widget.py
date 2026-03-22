"""
Zone Table Widget
=================

Editable table for managing zone data.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget,
    QTableWidgetItem, QPushButton, QMessageBox, QFileDialog,
    QHeaderView
)
from PyQt6.QtCore import Qt, pyqtSignal
import pandas as pd
import pandas as pd
import logging
from od_matrix_app.utils.template_utils import export_template

logger = logging.getLogger(__name__)


class ZoneTableWidget(QWidget):
    """
    Widget for editing zone data in table format.
    
    Features:
    - Add/remove rows
    - Editable cells
    - Import from Excel
    - Data validation
    
    Signals:
        zones_changed: Emitted when zone data modified
    """
    
    zones_changed = pyqtSignal()
    
    # Column indices (for clarity)
    COL_ZONE_ID = 0
    COL_NAME = 1
    COL_PRODUCTION = 2
    COL_ATTRACTION = 3
    COL_TYPE = 4
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
    
    def _setup_ui(self):
        """Create table and controls."""
        layout = QVBoxLayout()
        
        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels([
            "Zone ID", "Name", "Production", "Attraction", "Type"
        ])
        
        # Resize columns
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(self.COL_ZONE_ID, QHeaderView.ResizeMode.ResizeToContents)
        
        # Enable sorting
        self.table.setSortingEnabled(True)
        
        layout.addWidget(self.table)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        add_button = QPushButton("Add Row")
        add_button.clicked.connect(self._add_row)
        button_layout.addWidget(add_button)
        
        remove_button = QPushButton("Remove Selected")
        remove_button.clicked.connect(self._remove_selected)
        button_layout.addWidget(remove_button)
        
        import_button = QPushButton("Import from Excel")
        import_button.clicked.connect(self._import_from_excel)
        button_layout.addWidget(import_button)

        dl_template_button = QPushButton("Download Format")
        dl_template_button.clicked.connect(lambda: self._download_template())
        button_layout.addWidget(dl_template_button)
        
        button_layout.addStretch()
        
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
        
        # Connect change signals
        self.table.cellChanged.connect(self._on_cell_changed)
    
    def _add_row(self):
        """Add new empty row to table."""
        row = self.table.rowCount()
        self.table.insertRow(row)
        
        # Set default values
        # Default zone ID is row + 1 if possible, but improved logic to auto-increment from max would be better.
        # But simplistic row+1 is fine for now as user can edit.
        
        # Need to handle sorting? If sorted, insertRow might put it elsewhere.
        # For simplicity, disabling sorting during insert or finding max ID.
        
        max_id = 0
        for r in range(self.table.rowCount()):
            try:
                item = self.table.item(r, self.COL_ZONE_ID)
                if item:
                    z_id = int(item.text())
                    if z_id > max_id:
                        max_id = z_id
            except ValueError:
                pass
        
        next_id = max_id + 1
        
        self.table.blockSignals(True) # Prevent validation during setup
        
        self.table.setItem(row, self.COL_ZONE_ID, QTableWidgetItem(str(next_id)))
        self.table.setItem(row, self.COL_NAME, QTableWidgetItem(f"Zone {next_id}"))
        self.table.setItem(row, self.COL_PRODUCTION, QTableWidgetItem("0"))
        self.table.setItem(row, self.COL_ATTRACTION, QTableWidgetItem("0"))
        self.table.setItem(row, self.COL_TYPE, QTableWidgetItem("internal"))
        
        self.table.blockSignals(False)
        self.zones_changed.emit()
    
    def _remove_selected(self):
        """Remove selected rows from table."""
        selected_rows = set()
        for item in self.table.selectedItems():
            selected_rows.add(item.row())
        
        if not selected_rows:
            QMessageBox.warning(self, "No Selection", "Please select rows to remove.")
            return
        
        # Remove in reverse order to maintain indices
        self.table.blockSignals(True)
        for row in sorted(selected_rows, reverse=True):
            self.table.removeRow(row)
        self.table.blockSignals(False)
        
        self.zones_changed.emit()
    
    def _import_from_excel(self):
        """Import zone data from Excel file."""
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Select Excel File",
            "",
            "Excel Files (*.xlsx *.xls);;All Files (*)"
        )
        
        if not filename:
            return
        
        try:
            # Check for specific sheet from our template
            # We use openpyxl to inspect sheet names first without loading full data if possible, 
            # or just try to load "3_ZONES" first.
            
            # Using pandas with openpyxl engine
            xl = pd.ExcelFile(filename, engine='openpyxl')
            
            target_sheet_name = 0 # Default to first sheet
            header_row = 0
            
            if '3_ZONES' in xl.sheet_names:
                target_sheet_name = '3_ZONES'
                header_row = 2 # Row 3 (0-indexed is 2)
            
            # Read Excel
            df = pd.read_excel(filename, sheet_name=target_sheet_name, header=header_row)
            
            # Normalize column names to lowercase to be forgiving
            df.columns = df.columns.str.lower().str.strip()
            
            # Expected columns: zone_id, name, production, attraction
            # Try to map similar names
            col_map = {
                'id': 'zone_id',
                'zone_number': 'zone_id',
                'no': 'zone_id',
                'no_zona': 'zone_id',
                'zone': 'name',
                'nama': 'name',
                'nama_zona': 'name',
                'zone_name': 'name',
                'prod': 'production',
                'bangkitan': 'production',
                'produksi': 'production',
                'p': 'production',
                'attr': 'attraction',
                'tarikan': 'attraction',
                'a': 'attraction',
                'type': 'zone_type',
                'tipe': 'zone_type'
            }
            df.rename(columns=col_map, inplace=True)
            
            required_cols = ['zone_id', 'name', 'production', 'attraction']
            
            # Check availability
            # Note: For Network Template, Production and Attraction might be missing (Trip Gen comes later?)
            # But the widget requires them. We can default to 0 if missing.
            
            # If standard import, strict. If template import, lenient?
            # Let's be lenient generally or specifically if we found 3_ZONES.
            
            # Map required columns found
            found_cols = df.columns
            
            # Fill missing required columns with defaults
            if 'production' not in found_cols:
                df['production'] = 0
            if 'attraction' not in found_cols:
                df['attraction'] = 0
            if 'zone_type' not in found_cols:
                df['zone_type'] = 'internal'
                
            # Now check basic identity columns
            critical_cols = ['zone_id', 'name']
            missing = [col for col in critical_cols if col not in df.columns]
            
            if missing:
                QMessageBox.warning(
                    self,
                    "Invalid Format",
                    f"Excel must have columns: {', '.join(critical_cols)} (plus Production/Attraction optionally).\n"
                    f"Missing: {', '.join(missing)}\n\n"
                    "Tip: Pastikan tidak ada baris kosong atau baris teks tambahan di antara baris paling atas dan header tabel di file Excel Anda."
                )
                return

            # Convert to list of dicts
            zones = df.to_dict('records')
            
            # Clean data (handle NaN, strange values from template empty rows)
            clean_zones = []
            for z in zones:
                # Filter out rows where Zone ID is missing or 0
                try:
                    z_id = z.get('zone_id')
                    if pd.isna(z_id):
                        continue
                    if int(z_id) == 0:
                        continue
                        
                    # Handle NaN in other fields
                    safe_prod = z.get('production', 0)
                    safe_attr = z.get('attraction', 0)
                    
                    z['production'] = 0 if pd.isna(safe_prod) else safe_prod
                    z['attraction'] = 0 if pd.isna(safe_attr) else safe_attr
                    
                    if pd.isna(z.get('name')): z['name'] = f"Zone {int(z_id)}"
                    if pd.isna(z.get('zone_type')): z['zone_type'] = 'internal'
                    
                    clean_zones.append(z)
                except (ValueError, TypeError):
                    continue
            
            # Load into table
            self.load_zone_data(clean_zones)
            
            # P/A Validation Logic
            total_p = sum(float(z.get('production', 0)) for z in clean_zones)
            total_a = sum(float(z.get('attraction', 0)) for z in clean_zones)
            
            if total_p == 0 and total_a == 0:
                QMessageBox.warning(
                    self,
                    "Warning",
                    "Production dan Attraction semua bernilai 0.\n"
                    "Pastikan kolom 'Production' atau 'Bangkitan' dan 'Attraction' atau 'Tarikan' ada di sheet Excel Anda."
                )
            elif total_p > 0 and total_a > 0:
                imbalance = abs(total_p - total_a) / max(total_p, total_a)
                if imbalance > 0.05:
                    QMessageBox.warning(
                        self,
                        "Imbalance P/A Terdeteksi",
                        f"Imbalance P/A terdeteksi: ΣP={total_p:.0f}, ΣA={total_a:.0f} (selisih {imbalance*100:.1f}%).\n"
                        "Rekomendasi: normalisasi P/A sebelum menjalankan kalibrasi.\n"
                        "Perbedaan > 20% akan menyebabkan Furness tidak konvergen."
                    )
            
            QMessageBox.information(
                self,
                "Import Successful",
                f"Imported {len(clean_zones)} zones from Excel."
            )
            
        except ImportError:
             QMessageBox.critical(
                self,
                "Import Error",
                "Pandas or OpenPyXL library missing. Please install dependencies."
            )
        except Exception as e:
            logger.error(f"Excel import failed: {e}", exc_info=True)
            QMessageBox.critical(
                self,
                "Import Error",
                f"Failed to import Excel file:\n\n{str(e)}"
            )

    def _download_template(self):
        """Download Excel template."""
        export_template(self, 'zone')
    
    def _on_cell_changed(self, row: int, column: int):
        """Validate cell changes."""
        item = self.table.item(row, column)
        if not item:
            return
            
        text = item.text().strip()
        
        # Simple validation coloring
        is_valid = True
        
        try:
            if column == self.COL_ZONE_ID:
                int(text)
            elif column in [self.COL_PRODUCTION, self.COL_ATTRACTION]:
                val = float(text)
                if val < 0:
                    is_valid = False
            elif column == self.COL_TYPE:
                if text.lower() not in ['internal', 'external']:
                    is_valid = False
        except ValueError:
            is_valid = False
            
        if not is_valid:
             item.setBackground(Qt.GlobalColor.red)
             item.setToolTip("Invalid value")
        else:
             item.setBackground(Qt.GlobalColor.white) # Or default
             item.setToolTip("")
        
        self.zones_changed.emit()
    
    def get_zone_data(self) -> list:
        """
        Extract zone data from table.
        
        Returns:
            List of dicts: [{'zone_id': 1, 'name': 'Zone 1', ...}, ...]
        """
        zones = []
        
        for row in range(self.table.rowCount()):
            try:
                # Defensive retrieval
                id_item = self.table.item(row, self.COL_ZONE_ID)
                name_item = self.table.item(row, self.COL_NAME)
                prod_item = self.table.item(row, self.COL_PRODUCTION)
                attr_item = self.table.item(row, self.COL_ATTRACTION)
                type_item = self.table.item(row, self.COL_TYPE)
                
                if not all([id_item, name_item, prod_item, attr_item, type_item]):
                    continue
                
                zone_data = {
                    'zone_id': int(id_item.text()),
                    'name': name_item.text(),
                    'production': float(prod_item.text()),
                    'attraction': float(attr_item.text()),
                    'zone_type': type_item.text()
                }
                zones.append(zone_data)
            except (ValueError, AttributeError) as e:
                # Skip invalid rows or log
                logger.warning(f"Skipping invalid row {row}: {e}")
                continue
        
        return zones
    
    def load_zone_data(self, zones: list):
        """
        Populate table with zone data.
        
        Args:
            zones: List of Zone objects or dicts
        """
        self.table.blockSignals(True)
        self.table.setRowCount(0)  # Clear existing
        self.table.setSortingEnabled(False) # Turn off sorting during bulk load
        
        for zone in zones:
            row = self.table.rowCount()
            self.table.insertRow(row)
            
            # Handle both Zone objects and dicts
            if isinstance(zone, dict):
                zone_id = zone.get('zone_id', row + 1)
                name = zone.get('name', f'Zone {row + 1}')
                production = zone.get('production', 0)
                attraction = zone.get('attraction', 0)
                zone_type = zone.get('zone_type', 'internal')
            else:
                zone_id = zone.zone_id
                name = zone.name
                production = zone.production
                attraction = zone.attraction
                zone_type = zone.zone_type
            
            # Items
            # Note: Set data logic for sortable numbers
            id_item = QTableWidgetItem()
            id_item.setData(Qt.ItemDataRole.DisplayRole, int(zone_id))
            
            name_item = QTableWidgetItem(str(name))
            
            prod_item = QTableWidgetItem()
            prod_item.setData(Qt.ItemDataRole.DisplayRole, float(production))
            
            attr_item = QTableWidgetItem()
            attr_item.setData(Qt.ItemDataRole.DisplayRole, float(attraction))
            
            type_item = QTableWidgetItem(str(zone_type))
            
            self.table.setItem(row, self.COL_ZONE_ID, id_item)
            self.table.setItem(row, self.COL_NAME, name_item)
            self.table.setItem(row, self.COL_PRODUCTION, prod_item)
            self.table.setItem(row, self.COL_ATTRACTION, attr_item)
            self.table.setItem(row, self.COL_TYPE, type_item)
            
        self.table.setSortingEnabled(True)
        self.table.blockSignals(False)
    
    def validate_data(self) -> tuple:
        """
        Validate all zone data.
        
        Returns:
            (is_valid, error_message)
        """
        zones = self.get_zone_data()
        
        if not zones:
            # Empty is valid? Maybe user wants to start with 0.
            # But usually we need zones.
            # But "Save Zones" might want to allow clearing.
            # Let's say valid if empty, or warning.
            pass
        
        # Check duplicate IDs
        zone_ids = [z['zone_id'] for z in zones]
        duplicates = [x for x in zone_ids if zone_ids.count(x) > 1]
        if duplicates:
            unique_dupes = list(set(duplicates))
            return False, f"Duplicate zone IDs found: {unique_dupes}"
        
        # Check negative values (should be caught by cell validation but good double check)
        for z in zones:
            if z['production'] < 0 or z['attraction'] < 0:
                 return False, f"Zone {z['zone_id']} has negative production/attraction"
        
        return True, ""
