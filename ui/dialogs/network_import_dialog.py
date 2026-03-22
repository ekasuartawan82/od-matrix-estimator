"""
Network Import Dialog
"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QPushButton,
    QFileDialog, QMessageBox, QHBoxLayout
)
import pandas as pd
from typing import List, Dict
from od_matrix_app.utils.template_utils import export_template

class NetworkImportDialog(QDialog):
    """
    Dialog for importing network from Excel.
    
    Expected columns:
    - link_id: int
    - from_node: int
    - to_node: int
    - length_km: float
    - speed_kmh: float
    - lanes: int (optional, default 1)
    - road_type: str (optional)
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Import Network")
        self.setMinimumWidth(400)
        
        self.imported_data: List[Dict] = []
        self._setup_ui()
    
    def _setup_ui(self):
        """Setup dialog layout."""
        layout = QVBoxLayout(self)
        
        # Instructions
        info = QLabel(
            "Select Excel file with network links.\n\n"
            "Required columns:\n"
            "• link_id, from_node, to_node\n"
            "• length_km, speed_kmh\n\n"
            "Optional: lanes, road_type"
        )
        layout.addWidget(info)
        
        # Select file button
        self.select_button = QPushButton("Select Excel File...")
        self.select_button.clicked.connect(self._select_file)
        layout.addWidget(self.select_button)

        self.dl_template_button = QPushButton("Download Format")
        self.dl_template_button.clicked.connect(lambda: export_template(self, 'network'))
        layout.addWidget(self.dl_template_button)
        
        # Status label
        self.status_label = QLabel("No file selected")
        layout.addWidget(self.status_label)
        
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
        """Open file dialog and validate file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Network Excel File",
            "",
            "Excel Files (*.xlsx *.xls)"
        )
        
        if not file_path:
            return
        
        try:
            xl = pd.ExcelFile(file_path, engine='openpyxl')
            self.imported_data = []
            
            # --- Dynamic Header Detection Helper ---
            def load_sheet_robust(sheet_name):
                if sheet_name not in xl.sheet_names:
                    return None
                    
                try:
                    df_preview = pd.read_excel(file_path, sheet_name=sheet_name, nrows=10, header=None)
                except Exception:
                    return None
                    
                header_idx = -1
                
                # Strategy: Look for specific column names
                # Candidates must be specific to avoid matching titles like "Centroid" (contains "id")
                # We require matching at least one STRONG candidate or multiple weak ones.
                
                for idx, row in df_preview.iterrows():
                    row_str = " ".join([str(val).lower() for val in row.values])
                    
                    # 1. Skip obvious titles
                    if 'centroid connectors' in row_str and len(str(row.values[0])) > 20:
                         continue
                         
                    # 2. Strong Candidates (Unlikely in title)
                    strong_candidates = ['link_id', 'zone_id', 'from_node', 'to_node', 'link id', 'zone id']
                    if any(c in row_str for c in strong_candidates):
                        header_idx = idx
                        break
                    
                    # 3. Weak Candidates (Require corroboration)
                    # e.g. "ID" is weak (matches Centroid). "Node" is weak.
                    # Check if row has "ID" AND "Node" or "Zone"
                    if 'id' in row_str and ('node' in row_str or 'zone' in row_str or 'link' in row_str):
                         # Ensure "id" is not just part of "centroid"
                         # Simple hack: check if " id " or "id" is a distinct word?
                         # Or just trust that "ID" + "Node" is header.
                         header_idx = idx
                         break
                
                # Fallback to 2 (Row 3) if not found (Standard Template)
                if header_idx == -1:
                    header_idx = 2
                
                # Reload
                df = pd.read_excel(file_path, sheet_name=sheet_name, header=header_idx)
                return df

            def process_df(df, default_type):
                # Normalize
                df.columns = df.columns.astype(str).str.lower().str.strip()
                
                # Base Map (Roads)
                col_map = {
                    'link id': 'link_id', 'id': 'link_id',
                    'no link': 'link_id',
                    'from node': 'from_node', 'from': 'from_node', 'node start': 'from_node',
                    'to node': 'to_node', 'to': 'to_node', 'node end': 'to_node',
                    'length (km)': 'length_km', 'length': 'length_km', 'len': 'length_km',
                    'speed (km/h)': 'speed_kmh', 'speed': 'speed_kmh',
                    'lanes': 'lanes',
                    'road type': 'road_type', 'type': 'road_type',
                    # Indo
                    'panjang (km)': 'length_km', 'kecepatan (km/jam)': 'speed_kmh', 'tipe jalan': 'road_type'
                }
                
                # Connector Specifics
                if default_type == 'connector':
                   col_map.update({
                       'zone_id': 'zone_id_raw', 'zone id': 'zone_id_raw',
                       'node_id': 'to_node', 'node id': 'to_node'
                   })
                
                df.rename(columns=col_map, inplace=True)
                
                count = 0
                CENTROID_OFFSET = 100000 
                
                for i, row in df.iterrows():
                    # Safety check for required columns
                    if 'link_id' not in row: continue
                    
                    try:
                        # Value Extraction
                        l_km = float(row.get('length_km', 0.1))
                        s_kmh = float(row.get('speed_kmh', 40.0))
                        if pd.isna(s_kmh) or s_kmh <= 0: s_kmh = 40.0
                        if l_km <= 0: l_km = 0.01 
                        
                        # Node Handling
                        if default_type == 'connector':
                            # Transform Zone ID -> Centroid Node ID
                            if 'zone_id_raw' not in row:
                                raise ValueError("Missing 'Zone_ID' for connector")
                            
                            z_id = int(row['zone_id_raw'])
                            from_n = CENTROID_OFFSET + z_id
                            to_n = int(row['to_node'])
                            s_kmh = 9999.0 # Virtual
                        else:
                            from_n = int(row['from_node'])
                            to_n = int(row['to_node'])

                        # Check Directionality
                        items_to_add = []
                        
                        # Primary Link (Forward)
                        # CRITICAL: Apply Offset to Connector Link IDs to avoid collision with Road Link IDs (1..N)
                        link_id = int(row['link_id'])
                        if default_type == 'connector':
                            link_id += 100000 # Offset Forward Connectors

                        # Capacity Handling
                        raw_cap = row.get('capacity')
                        if raw_cap and not pd.isna(raw_cap):
                             cap = float(raw_cap)
                        else:
                             # Default Defaults
                             if default_type == 'connector':
                                 cap = 99999.0
                             else:
                                 # Indo capacity estimate: 1800-2000 pcu/h/lane
                                 lanes = int(row.get('lanes', 1))
                                 cap = lanes * 2000.0

                        item = {
                            'link_id': link_id,
                            'from_node': from_n,
                            'to_node': to_n,
                            'length_km': l_km,
                            'speed_kmh': s_kmh,
                            'lanes': int(row.get('lanes', 1)),
                            'road_type': str(row.get('road_type', '')),
                            'link_type': default_type,
                            'capacity': cap
                        }
                        items_to_add.append(item)
                        
                        # Reverse Link (for Connectors only, or if direction='both')
                        # Connectors usually imply bidirectional access to zone
                        if default_type == 'connector':
                             # Check if explicit direction column prevents this?
                             # Default to BOTH for connectors if not specified
                             direction = str(row.get('direction', 'both')).lower()
                             
                             if 'both' in direction or 'call' in direction:
                                 # Create Reverse Link
                                 rev_item = item.copy()
                                 # Ensure unique ID. Use DIFFERENT large offset base on Original ID
                                 # Original: 1. Fwd: 100001. Rev: 200001.
                                 rev_item['link_id'] = int(row['link_id']) + 200000 
                                 rev_item['from_node'] = to_n
                                 rev_item['to_node'] = from_n
                                 items_to_add.append(rev_item)
                        
                        self.imported_data.extend(items_to_add)
                        count += len(items_to_add)
                        
                    except KeyError as e:
                        # Re-raise with debugging info if critical
                        missing_col = str(e).strip("'")
                        # Only raise if it's a critical missing column
                        if missing_col in ['link_id', 'from_node', 'to_node', 'zone_id_raw']:
                             # This raises to outer scope (process_df caller)
                             raise ValueError(f"Missing column '{missing_col}' in sheet '{default_type}'. Found: {list(df.columns)}")
                    except (ValueError, TypeError) as e:
                        # Catch data conversion errors (parsing float), but NOT our specific Missing Column error
                         if "Missing column" in str(e):
                             raise e
                         continue
                        
                if count == 0 and len(df) > 0:
                     raise ValueError(f"Found {len(df)} rows in {default_type} but failed to import any. Check column names: {list(df.columns)}")

                return count

            # 1. Road Links
            total_links = 0
            df_links = load_sheet_robust('2_LINKS')
            if df_links is not None:
                total_links += process_df(df_links, 'road')
            elif len(xl.sheet_names) > 0:
                # Fallback
                df_fallback = load_sheet_robust(xl.sheet_names[0])
                if df_fallback is not None:
                     total_links += process_df(df_fallback, 'road')
                
            # 2. Connectors
            total_conns = 0
            df_conns = load_sheet_robust('4_CENTROID_CONNECTORS')
            if df_conns is not None:
                total_conns += process_df(df_conns, 'connector')
            
            if not self.imported_data:
                 raise ValueError("No valid data found in sheets.")
            
            # Update status
            self.status_label.setText(
                f"✓ Loaded {total_links} roads, {total_conns} connectors."
            )
            self.ok_button.setEnabled(True)
            
        except Exception as e:
            QMessageBox.critical(self, "Import Error", f"{str(e)}")
            self.imported_data = []
            self.ok_button.setEnabled(False)
