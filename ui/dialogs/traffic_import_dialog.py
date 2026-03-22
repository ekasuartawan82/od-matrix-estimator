"""
Traffic Counts Import Dialog
"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QPushButton,
    QFileDialog, QMessageBox, QHBoxLayout
)
import pandas as pd
from typing import List, Dict, Set
from od_matrix_app.utils.template_utils import export_template

class TrafficCountsImportDialog(QDialog):
    """
    Dialog for importing traffic counts from Excel.
    
    Expected columns:
    - link_id: int (Must match existing network link)
    - volume: float
    - direction: str (optional, default 'bidirectional')
    - reliability: str (optional, default 'high')
    """
    
    def __init__(self, valid_link_ids: Set[int], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Import Traffic Counts")
        self.setMinimumWidth(450)
        self.valid_link_ids = valid_link_ids
        
        self.imported_data: List[Dict] = []
        self._setup_ui()
    
    def _setup_ui(self):
        """Setup dialog layout."""
        layout = QVBoxLayout(self)
        
        # Instructions
        info = QLabel(
            "Select Excel file with traffic counts.\n\n"
            "Required columns:\n"
            "• link_id, volume\n\n"
            "Optional: direction (inbound/outbound/bidirectional), reliability"
        )
        layout.addWidget(info)
        
        # Select file button
        self.select_button = QPushButton("Select Excel File...")
        self.select_button.clicked.connect(self._select_file)
        layout.addWidget(self.select_button)

        self.dl_template_button = QPushButton("Download Format")
        self.dl_template_button.clicked.connect(lambda: export_template(self, 'counts'))
        layout.addWidget(self.dl_template_button)
        
        # Status label
        self.status_label = QLabel("No file selected")
        layout.addWidget(self.status_label)
        
        # Warning label for invalid links
        self.warning_label = QLabel("")
        self.warning_label.setStyleSheet("color: red")
        self.warning_label.setWordWrap(True)
        layout.addWidget(self.warning_label)
        
        # OK/Cancel
        button_layout = QHBoxLayout()
        self.ok_button = QPushButton("Import")
        self.ok_button.clicked.connect(self.accept)
        self.ok_button.setEnabled(False)
        button_layout.addWidget(self.ok_button)
        
        cancel_button = QPushButton("Cancel")
        cancel_button.clicked.connect(self.reject)
        button_layout.addWidget(cancel_button)
        
        layout.addLayout(button_layout)
    
    def _select_file(self):
        """Open file dialog and validate."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Traffic Counts Excel",
            "",
            "Excel Files (*.xlsx *.xls)"
        )
        
        if not file_path:
            return
        
        try:
            # Detect sheet
            xl = pd.ExcelFile(file_path, engine='openpyxl')
            target_sheet = 0
            header_row = 0
            
            if '5_TRAFFIC_COUNTS' in xl.sheet_names:
                target_sheet = '5_TRAFFIC_COUNTS'
                header_row = 2
                
            df = pd.read_excel(file_path, sheet_name=target_sheet, header=header_row)
            
            # Normalize and Rename
            df.columns = df.columns.str.lower().str.strip()
            
            # Remove potential duplicate columns (e.g. if file has 'id' and 'link id')
            # Priority: 'link_id' > 'link id' > 'id'
            
            col_map = {
                'link id': 'link_id',
                'id': 'link_id',
                'id_ruas': 'link_id',
                'volume': 'volume',
                'vol': 'volume',
                'total_volume': 'volume',
                'volume_smp': 'volume',
                'observed_volume': 'volume', # Added
                'observed volume': 'volume', # Added
                'direction': 'direction',
                'arah': 'direction',
                'reliability': 'reliability',
                'reliabilitas': 'reliability'
            }
            
            # Safe Rename: Check conflicts
            # If multiple source columns map to 'link_id', pick the first valid one and drop others PRIOR to rename
            # actually, rename(columns=map) will merge them if they exist? No, it raises error or keeps duplicates.
            # Pandas rename keeps duplicates.
            
            # We want to normalize.
            # Strategy: Iterate map, find first matching col, rename it, remove others from map/df?
            
            new_columns = {}
            seen_targets = set()
            
            # Prepare rename dict but handle duplicates
            # If we simply rename, we might get multiple 'link_id'.
            # So we renamed, then we pick one.
            
            df.rename(columns=col_map, inplace=True)
            
            # Remove duplicate columns if any (keep first)
            df = df.loc[:, ~df.columns.duplicated()]
            
            # 1. Validation: Columns
            # Check for volume
            if 'volume' not in df.columns:
                 raise ValueError("Missing column: 'volume' or 'observed_volume'")
            
            required = ['link_id']
            missing = [c for c in required if c not in df.columns]
            if missing:
                raise ValueError(f"Missing columns: {', '.join(missing)}")
            
            # 2. Validation: Link IDs
            # Robust conversion handling non-numeric garbage
            # Ensure link_id is numeric
            df['link_id'] = pd.to_numeric(df['link_id'], errors='coerce')
            df.dropna(subset=['link_id'], inplace=True)
            df['link_id'] = df['link_id'].astype(int)
            
            file_link_ids = set(df['link_id'])
            
            # Also filter out 0 or negative IDs just in case
            file_link_ids = {x for x in file_link_ids if x > 0}
            
            invalid_ids = file_link_ids - self.valid_link_ids
            
            if invalid_ids:
                # Truncate list if too long
                invalid_list = sorted(list(invalid_ids))[:10]
                suffix = "..." if len(invalid_ids) > 10 else ""
                
                raise ValueError(
                    f"Found {len(invalid_ids)} counts referencing non-existent Link IDs:\n"
                    f"{invalid_list}{suffix}\n\n"
                    f"{invalid_list}{suffix}\n\n"
                    "Ensure these Link IDs exist in your loaded Network.\n"
                    "If you recently imported links, please SAVE the Network first."
                )
            
            # Process Data
            self.imported_data = []
            for _, row in df.iterrows():
                vol = row['volume']
                if vol < 0:
                    raise ValueError(f"Negative volume found for link {row['link_id']}")
                    
                data = {
                    'link_id': int(row['link_id']),
                    'volume': float(vol),
                    'direction': str(row.get('direction', 'bidirectional')),
                    'reliability': str(row.get('reliability', 'high'))
                }
                self.imported_data.append(data)
                
            self.status_label.setText(f"✓ Loaded {len(self.imported_data)} valid counts")
            self.warning_label.setText("")
            self.ok_button.setEnabled(True)
            
        except Exception as e:
            self.status_label.setText("Import Failed")
            self.warning_label.setText(str(e))
            self.imported_data = []
            self.ok_button.setEnabled(False)
            QMessageBox.critical(self, "Import Error", str(e))
