"""
Link Details Dialog.
Allows editing link properties and calculating capacity using PKJI 2023.
"""
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox, 
    QPushButton, QDialogButtonBox, QGroupBox, QFormLayout, QMessageBox
)
from PyQt6.QtCore import Qt
from od_matrix_app.services.capacity_calculator import CapacityCalculator
from od_matrix_app.ui.dialogs.pkji_reference_dialog import PKJIReferenceDialog
from od_matrix_app.utils.pkji_2023_reference import FRICTION_CLASSES, FRICTION_CLASS_NAMES, CITY_SIZE_FACTORS

class LinkDetailsDialog(QDialog):
    def __init__(self, project_id, link_id, uow, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Link Details - ID {link_id}")
        self.setMinimumWidth(500)
        
        self.project_id = project_id
        self.link_id = link_id
        self.uow = uow
        
        # Load link
        self.link = uow.network_links.get_by_id(link_id)
        if not self.link:
            raise ValueError(f"Link {link_id} not found")
            
        self._setup_ui()
        self._load_data()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Basic Info Group
        info_group = QGroupBox("Link Information")
        info_layout = QFormLayout()
        
        self.lbl_id = QLabel()
        self.lbl_from = QLabel()
        self.lbl_to = QLabel()
        self.inp_name = QLineEdit()
        self.inp_length = QLineEdit()
        
        info_layout.addRow("Link ID:", self.lbl_id)
        info_layout.addRow("From Node:", self.lbl_from)
        info_layout.addRow("To Node:", self.lbl_to)
        info_layout.addRow("Name:", self.inp_name)
        info_layout.addRow("Length (km):", self.inp_length)
        
        info_group.setLayout(info_layout)
        layout.addWidget(info_group)
        
        # Geometry Group
        geo_group = QGroupBox("Road Geometry")
        geo_layout = QFormLayout()
        
        self.inp_lanes = QLineEdit()
        self.inp_width = QLineEdit() # Not in model but useful for calc
        self.cmb_road_type = QComboBox()
        self.cmb_road_type.addItems(['2/2-TT', '4/2-T', '6/2-T', 'One-Way', 'Arterial', 'Collector', 'Local'])
        
        geo_layout.addRow("Lanes:", self.inp_lanes)
        geo_layout.addRow("Width (m):", self.inp_width) # Virtual field for calc
        geo_layout.addRow("Road Type:", self.cmb_road_type)
        
        geo_group.setLayout(geo_layout)
        layout.addWidget(geo_group)
        
        # PKJI Calculation Group
        pkji_group = QGroupBox("PKJI 2023 Capacity Calculation")
        pkji_layout = QVBoxLayout()
        form_pkji = QFormLayout()
        
        self.cmb_friction = QComboBox()
        for code in FRICTION_CLASSES:
            self.cmb_friction.addItem(f"{code} - {FRICTION_CLASS_NAMES[code]}", code)
            
        self.cmb_city_size = QComboBox()
        # Add ranges
        self.cmb_city_size.addItem("Select City Size...", None)
        for min_p, max_p, fac in CITY_SIZE_FACTORS:
            label = f"{min_p}-{max_p} Million (FCUK={fac})"
            if max_p > 50: label = f"> {min_p} Million (FCUK={fac})"
            val = (min_p + max_p)/2 if max_p < 50 else min_p + 0.1
            self.cmb_city_size.addItem(label, val)
            
        form_pkji.addRow("Friction Class:", self.cmb_friction)
        form_pkji.addRow("City Size:", self.cmb_city_size)
        
        pkji_layout.addLayout(form_pkji)
        
        btn_layout = QHBoxLayout()
        self.btn_ref = QPushButton("View Reference Tables")
        self.btn_ref.clicked.connect(self._show_reference)
        self.btn_calc = QPushButton("Calculate Capacity")
        self.btn_calc.clicked.connect(self._calculate_capacity)
        
        btn_layout.addWidget(self.btn_ref)
        btn_layout.addWidget(self.btn_calc)
        pkji_layout.addLayout(btn_layout)
        
        pkji_group.setLayout(pkji_layout)
        layout.addWidget(pkji_group)
        
        # Result Group
        res_group = QGroupBox("Capacity")
        res_layout = QFormLayout()
        self.inp_capacity = QLineEdit()
        res_layout.addRow("Capacity (veh/h):", self.inp_capacity)
        res_group.setLayout(res_layout)
        layout.addWidget(res_group)
        
        # Buttons
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        
    def _load_data(self):
        l = self.link
        self.lbl_id.setText(str(l.link_id))
        self.lbl_from.setText(str(l.source_node_id)) # Display DB ID, ideally display Node ID but expensive lookup
        self.lbl_to.setText(str(l.target_node_id))
        self.inp_name.setText(l.name or "")
        self.inp_length.setText(str(l.length))
        self.inp_lanes.setText(str(l.lanes))
        
        # Road Type
        idx = self.cmb_road_type.findText(l.road_type)
        if idx >= 0: self.cmb_road_type.setCurrentIndex(idx)
        
        # Capacity
        self.inp_capacity.setText(str(l.capacity))
        
        # Defaults for PKJI
        # Use defaults if not stored (we don't store inputs in DB currently)
        self.inp_width.setText(str(l.lanes * 3.5)) # Guess
        
    def _show_reference(self):
        dlg = PKJIReferenceDialog(self)
        dlg.exec()
        
    def _calculate_capacity(self):
        try:
            lanes = int(self.inp_lanes.text())
            width = float(self.inp_width.text())
            road_type = self.cmb_road_type.currentText()
            friction_code = self.cmb_friction.currentData()
            city_pop = self.cmb_city_size.currentData()
            
            if city_pop is None:
                QMessageBox.warning(self, "Input Error", "Please select a City Size.")
                return

            capacity = CapacityCalculator.calculate_capacity(
                road_type=road_type,
                lanes=lanes,
                width=width,
                friction_class=friction_code,
                city_size_pop=float(city_pop)
            )
            
            self.inp_capacity.setText(str(capacity))
            QMessageBox.information(self, "Success", f"Calculated Capacity: {capacity:.2f}")
            
        except ValueError:
            QMessageBox.warning(self, "Error", "Please enter valid numbers for Lanes and Width.")
            
    def _save(self):
        try:
            self.link.name = self.inp_name.text()
            self.link.length = float(self.inp_length.text())
            self.link.lanes = int(self.inp_lanes.text())
            self.link.road_type = self.cmb_road_type.currentText()
            self.link.capacity = float(self.inp_capacity.text())
            
            self.uow.commit() # Or flush? Usually commit in services, but UI often commits for small edits.
            # Ideally use a service update_link().
            # For this quick fix, I'll commit here if uow allows.
            # But the caller might own UoW.
            self.uow.commit()
            self.accept()
            
        except ValueError:
             QMessageBox.warning(self, "Error", "Invalid input values.")
