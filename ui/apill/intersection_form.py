from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QGroupBox, QFormLayout, 
    QLineEdit, QComboBox, QPushButton, QScrollArea, QHBoxLayout, QMessageBox
)
from PySide6.QtCore import Signal
from sqlalchemy.orm import Session
from od_matrix_app.database.session import get_session 
from od_matrix_app.repositories.apill.intersection_repository import IntersectionRepository
from od_matrix_app.database.apill.intersection_models import Intersection, Approach
from .approach_widget import ApproachWidget

class IntersectionForm(QWidget):
    """
    Form for editing Intersection Geometry and Environmental Data.
    Step 1 of Analysis.
    """
    # Signal emitted when intersection is saved (passes intersection_id)
    intersection_saved = Signal(object)
    
    def __init__(self):
        super().__init__()
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Section 1: Basic Info
        self.info_group = QGroupBox("Informasi Simpang")
        info_layout = QFormLayout()
        
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Contoh: Simpang Gerokgak")
        self.location_input = QLineEdit()
        self.surveyor_input = QLineEdit()
        
        info_layout.addRow("Nama Simpang:", self.name_input)
        info_layout.addRow("Lokasi:", self.location_input)
        info_layout.addRow("Surveyor:", self.surveyor_input)
        
        self.info_group.setLayout(info_layout)
        
        # Section 2: Environmental Factors
        self.env_group = QGroupBox("Kondisi Lingkungan (Faktor Penyesuaian)")
        env_layout = QFormLayout()
        
        self.city_size_combo = QComboBox()
        self.city_size_combo.addItems(["VeryLarge (>3M)", "Large (1-3M)", "Medium (0.5-1M)", "Small (<0.5M)"])
        
        self.side_friction_combo = QComboBox()
        self.side_friction_combo.addItems(["Low", "Medium", "High", "VeryHigh"])
        
        self.area_type_combo = QComboBox()
        self.area_type_combo.addItems(["Commercial", "Residential", "Access"])
        
        env_layout.addRow("Ukuran Kota:", self.city_size_combo)
        env_layout.addRow("Hambatan Samping:", self.side_friction_combo)
        env_layout.addRow("Tipe Area:", self.area_type_combo)
        
        self.env_group.setLayout(env_layout)
        
        # Section 3: Approaches
        self.approaches_group = QGroupBox("Data Pendekat (Approaches)")
        approaches_main_layout = QVBoxLayout()
        
        # Control Bar (Add Buttons)
        controls_layout = QHBoxLayout()
        self.direction_combo = QComboBox()
        self.direction_combo.addItems(["North", "South", "East", "West"])
        self.btn_add_approach = QPushButton("Tambah Kaki Simpang")
        self.btn_add_approach.clicked.connect(self._add_approach)
        
        controls_layout.addWidget(QLabel("Arah:"))
        controls_layout.addWidget(self.direction_combo)
        controls_layout.addWidget(self.btn_add_approach)
        controls_layout.addStretch()
        
        # Scroll Area for Approaches
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.approaches_container = QWidget()
        self.approaches_layout = QVBoxLayout(self.approaches_container)
        self.approaches_layout.addStretch() # Push items up
        scroll.setWidget(self.approaches_container)
        
        approaches_main_layout.addLayout(controls_layout)
        approaches_main_layout.addWidget(scroll)
        self.approaches_group.setLayout(approaches_main_layout)
        
        # Save Button
        self.btn_save = QPushButton("Simpan Data Inventarisasi")
        self.btn_save.clicked.connect(self._save_data)
        
        layout.addWidget(self.info_group)
        layout.addWidget(self.env_group)
        layout.addWidget(self.approaches_group, stretch=1) # Give more space to approaches
        layout.addWidget(self.btn_save)
        
        # Track added approaches
        self.approach_widgets = {} # Direction -> Widget

    def _add_approach(self):
        direction = self.direction_combo.currentText()
        
        if direction in self.approach_widgets:
            return # Already exists
            
        widget = ApproachWidget(direction)
        widget.delete_requested.connect(lambda: self._remove_approach(direction))
        
        # Add widget before the stretch item (last item)
        count = self.approaches_layout.count()
        # count-1 is the stretch item
        self.approaches_layout.insertWidget(count-1, widget)
        
        self.approach_widgets[direction] = widget
        
    def _remove_approach(self, direction):
        if direction in self.approach_widgets:
            widget = self.approach_widgets.pop(direction)
            widget.deleteLater()
            
    def _save_data(self):
        """Save intersection data to database"""
        # Validate inputs
        if not self.name_input.text().strip():
            QMessageBox.warning(self, "Validasi", "Nama simpang harus diisi!")
            return
        
        if len(self.approach_widgets) < 3:
            QMessageBox.warning(self, "Validasi", "Minimal 3 pendekat diperlukan (T-junction)!")
            return
        
        try:
            # Get database session
            session = get_session()
            repo = IntersectionRepository(session)
            
            # Parse city size from combo text (extract key from "Large (1-3M)" format)
            city_size_text = self.city_size_combo.currentText()
            city_size = city_size_text.split()[0]  # Extract "Large" from "Large (1-3M)"
            
            # Create intersection
            intersection = Intersection(
                project_id=self._get_current_project_id(),
                name=self.name_input.text().strip(),
                area_type=self.area_type_combo.currentText(),
                city_size=city_size,
                side_friction=self.side_friction_combo.currentText(),
                surveyor_name=self.surveyor_input.text().strip()
            )
            
            # Create approaches
            for approach_widget in self.approach_widgets.values():
                approach_data = approach_widget.get_data()
                
                approach = Approach(
                    direction=approach_data['direction'],
                    width_total=approach_data['width_total'],
                    width_effective=approach_data['width_effective'],
                    median=approach_data['median'],
                    median_width=approach_data['median_width'],
                    parking=approach_data['parking'],
                    parking_width=approach_data['parking_width'],
                    gradient=approach_data['gradient']
                )
                
                intersection.approaches.append(approach)
            
            # Save to database
            saved = repo.create_intersection(intersection)
            
            # Success message
            QMessageBox.information(
                self, 
                "Sukses", 
                f"Data simpang '{saved.name}' berhasil disimpan!\\nID: {saved.id}"
            )
            
            # Emit signal so Main Window can refresh list
            self.intersection_saved.emit(saved.id)
            
            session.close()
            
        except Exception as e:
            QMessageBox.critical(
                self, 
                "Error", 
                f"Gagal menyimpan data:\\n{str(e)}"
            )
    
    def _get_current_project_id(self):
        """
        Get current project ID from application context.
        For now, return dummy UUID. Day 11: Implement proper project selection.
        """
        import uuid
        # In a real app, this would come from the selected project in the sidebar
        # For validation MVP, we need a valid project ID if constraints exist, 
        # or we might need to create a dummy project if none exists.
        # But for now let's just generate one, knowing it might violate FK if project doesn't exist.
        # Ideally, we should fetch the 'Default Project' or create one.
        return 1 # Using ID 1 assuming seed data or lenient constraints for MVP
