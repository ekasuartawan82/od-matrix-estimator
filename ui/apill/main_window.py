"""
Main Window for APILL Module - UPDATED for Cross-Tab Integration
"""
from PySide6.QtWidgets import (
    QMainWindow, QTabWidget, QVBoxLayout, QWidget, QLabel,
    QComboBox, QHBoxLayout, QGroupBox, QPushButton
)
from PySide6.QtCore import Qt

from .intersection_form import IntersectionForm
from .volume_form import VolumeForm
from .phase_editor import PhaseEditor
from .results_view import ResultsView

from od_matrix_app.database.session import get_session
from od_matrix_app.repositories.apill.intersection_repository import IntersectionRepository
from od_matrix_app.repositories.apill.volume_repository import VolumeRepository


class APillMainWindow(QMainWindow):
    """
    Main Window for APILL Module.
    Manages intersection selection and cross-tab data flow.
    """
    def __init__(self):
        super().__init__()
        self.setWindowTitle("APILL - Analisis Simpang Bersinyal (PKJI 2023)")
        self.resize(1024, 768)
        
        # Central widget
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        main_layout = QVBoxLayout(self.central_widget)
        
        # ===== SECTION 1: INTERSECTION SELECTOR (NEW) =====
        selector_group = QGroupBox("Pilih Simpang untuk Dianalisis")
        selector_layout = QHBoxLayout()
        
        selector_layout.addWidget(QLabel("<b>Simpang:</b>"))
        
        # Dropdown to select intersection
        self.intersection_combo = QComboBox()
        self.intersection_combo.setMinimumWidth(300)
        self.intersection_combo.currentIndexChanged.connect(self._on_intersection_changed)
        selector_layout.addWidget(self.intersection_combo)
        
        # Refresh button
        self.btn_refresh = QPushButton("🔄 Refresh")
        self.btn_refresh.clicked.connect(self._load_intersections)
        selector_layout.addWidget(self.btn_refresh)
        
        selector_layout.addStretch()
        
        selector_group.setLayout(selector_layout)
        main_layout.addWidget(selector_group)
        
        # ===== SECTION 2: TABS =====
        self.tabs = QTabWidget()
        
        # Initialize sub-components
        self.intersection_form = IntersectionForm()
        self.volume_form = VolumeForm()
        self.phase_editor = PhaseEditor()
        self.results_view = ResultsView()
        
        # Connect signals
        self.intersection_form.intersection_saved.connect(self._on_intersection_saved)
        self.volume_form.volume_saved.connect(self._on_volume_saved)
        
        # Add Tabs
        self.tabs.addTab(self.intersection_form, "1. Inventarisasi Geometry")
        self.tabs.addTab(self.volume_form, "2. Volume Lalu Lintas")
        self.tabs.addTab(self.phase_editor, "3. Pengaturan Sinyal")
        self.tabs.addTab(self.results_view, "4. Hasil Analisis")
        
        main_layout.addWidget(self.tabs)
        
        # Status Bar
        self.statusBar().showMessage("Ready - Silakan pilih simpang atau buat baru")
        
        # Load intersections on startup
        self._load_intersections()
    
    def _load_intersections(self):
        """Load all intersections into dropdown"""
        self.intersection_combo.blockSignals(True) # Prevent triggering change while loading
        self.intersection_combo.clear()
        
        try:
            session = get_session()
            repo = IntersectionRepository(session)
            
            # Get all intersections (for now, get first project)
            # TODO: Add project selection when integrating with OD Matrix module
            from od_matrix_app.database.apill.intersection_models import Intersection
            intersections = session.query(Intersection).all()
            
            if not intersections:
                self.intersection_combo.addItem("(Belum ada simpang - Buat di Tab 1)", None)
                session.close()
                self.intersection_combo.blockSignals(False)
                return
            
            # Populate dropdown
            for intersection in intersections:
                self.intersection_combo.addItem(
                    f"{intersection.name} - {intersection.area_type}",
                    intersection.id  # Store ID as user data
                )
            
            session.close()
            
        except Exception as e:
            self.statusBar().showMessage(f"Error loading intersections: {str(e)}")
            
        self.intersection_combo.blockSignals(False)
            
        # Auto-select first intersection if available
        if self.intersection_combo.count() > 0:
            self.intersection_combo.setCurrentIndex(0)
            # Manually trigger change since we blocked signals or if index 0 was already selected (logic safety)
            # actually blocked signals prevents it. So we call handler manually if needed, 
            # OR we just let setCurrentIndex trigger it if we unblock first.
            # But setCurrentIndex(0) only triggers if it changes. If it was empty and now has items, it changes.
            # Safe way:
            self._on_intersection_changed(self.intersection_combo.currentIndex())
    
    def _on_intersection_changed(self, index):
        """Handle intersection selection change"""
        intersection_id = self.intersection_combo.itemData(index)
        
        if intersection_id is None:
            return  # No intersection selected
        
        # Update all tabs with selected intersection
        self.volume_form.set_intersection(intersection_id)
        self.phase_editor.set_intersection(intersection_id)
        
        # For results view, we need both intersection and volume
        # Load latest volume snapshot for this intersection
        self._load_latest_volume(intersection_id)
        
        self.statusBar().showMessage(f"Simpang dipilih: {self.intersection_combo.currentText()}")
    
    def _load_latest_volume(self, intersection_id):
        """Load latest volume snapshot for selected intersection"""
        try:
            session = get_session()
            repo = VolumeRepository(session)
            
            snapshots = repo.get_snapshots_for_intersection(intersection_id)
            
            if snapshots:
                # Use most recent snapshot
                latest = snapshots[0]
                self.results_view.set_data(intersection_id, latest.id)
            else:
                # No volume data yet
                self.results_view.set_data(intersection_id, None)
            
            session.close()
            
        except Exception as e:
            self.statusBar().showMessage(f"Error loading volume: {str(e)}")
    
    def _on_intersection_saved(self, intersection_id):
        """Handle new intersection created in Inventory tab"""
        # Reload intersection list
        self._load_intersections()
        
        # Select the newly created intersection
        found_index = -1
        for i in range(self.intersection_combo.count()):
            if self.intersection_combo.itemData(i) == intersection_id:
                found_index = i
                break
        
        if found_index >= 0:
             self.intersection_combo.setCurrentIndex(found_index)
        
        self.statusBar().showMessage("✅ Simpang berhasil disimpan dan dipilih")
    
    def _on_volume_saved(self, volume_snapshot_id):
        """Handle new volume saved in Volume tab"""
        # Reload volume data for results view
        intersection_id = self.intersection_combo.currentData()
        if intersection_id:
            self._load_latest_volume(intersection_id)
        
        self.statusBar().showMessage("✅ Volume berhasil disimpan")
