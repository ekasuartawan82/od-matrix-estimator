"""
Signal Phase Editor - Matrix Approach
Allows defining which movements get green signal in each phase.
Includes conflict detection to prevent unsafe phase assignments.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QGroupBox, QSpinBox, QMessageBox, QTextEdit,
    QHeaderView
)
from PySide6.QtCore import Qt
from sqlalchemy.orm import Session

from od_matrix_app.database.session import get_session
from od_matrix_app.repositories.apill.phase_repository import PhaseRepository
from od_matrix_app.database.apill.signal_models import SignalPhase, PhaseMovement


class PhaseEditor(QWidget):
    """Matrix-based phase editor with conflict detection"""
    
    # Conflict rules (simplified for MVP)
    CONFLICTS = {
        # Opposing movements conflict
        ('North-Through', 'South-Left'): True,
        ('South-Through', 'North-Left'): True,
        ('East-Through', 'West-Left'): True,
        ('West-Through', 'East-Left'): True,
        
        # Crossing movements conflict
        ('North-Through', 'East-Through'): True,
        ('North-Through', 'West-Through'): True,
        ('South-Through', 'East-Through'): True,
        ('South-Through', 'West-Through'): True,
        
        # Left turns across opposing through
        ('North-Left', 'South-Through'): True,
        ('South-Left', 'North-Through'): True,
        ('East-Left', 'West-Through'): True,
        ('West-Left', 'East-Through'): True,
        
        # Right turns are generally OK (no conflicts for MVP)
    }
    
    def __init__(self):
        super().__init__()
        self.intersection_id = None
        self.num_phases = 3  # Default: 3-phase signal
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Section 1: Phase Count Selection
        count_group = QGroupBox("Jumlah Fase")
        count_layout = QHBoxLayout()
        
        count_layout.addWidget(QLabel("Jumlah Fase:"))
        self.phase_count_spin = QSpinBox()
        self.phase_count_spin.setRange(2, 4)
        self.phase_count_spin.setValue(3)
        self.phase_count_spin.valueChanged.connect(self._rebuild_matrix)
        
        count_layout.addWidget(self.phase_count_spin)
        count_layout.addStretch()
        
        count_group.setLayout(count_layout)
        
        # Section 2: Phase Assignment Matrix
        matrix_group = QGroupBox("Matriks Penugasan Fase")
        matrix_layout = QVBoxLayout()
        
        instruction = QLabel(
            "<i>Centang gerakan yang mendapat sinyal hijau pada setiap fase. "
            "Sistem akan otomatis deteksi konflik.</i>"
        )
        instruction.setWordWrap(True)
        matrix_layout.addWidget(instruction)
        
        # Table
        self.phase_matrix = QTableWidget()
        # self._rebuild_matrix() moved to end
        
        matrix_layout.addWidget(self.phase_matrix)
        matrix_group.setLayout(matrix_layout)
        
        # Section 3: Timing Input
        timing_group = QGroupBox("Waktu Sinyal")
        timing_layout = QVBoxLayout()
        
        self.timing_table = QTableWidget()
        self.timing_table.setColumnCount(4)
        self.timing_table.setHorizontalHeaderLabels([
            "Fase", "Hijau (detik)", "Kuning (detik)", "Merah Semua (detik)"
        ])
        self.timing_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self._rebuild_timing_table()
        
        timing_layout.addWidget(self.timing_table)
        timing_group.setLayout(timing_layout)
        
        # Section 4: Preview
        preview_group = QGroupBox("Preview Konfigurasi")
        preview_layout = QVBoxLayout()
        
        self.preview_text = QTextEdit()
        self.preview_text.setReadOnly(True)
        self.preview_text.setMaximumHeight(150)
        
        preview_layout.addWidget(self.preview_text)
        preview_group.setLayout(preview_layout)
        
        # Section 5: Actions
        action_layout = QHBoxLayout()
        
        self.btn_validate = QPushButton("Validasi Konflik")
        self.btn_validate.clicked.connect(self._validate_conflicts)
        
        self.btn_save = QPushButton("Simpan Pengaturan Sinyal")
        self.btn_save.clicked.connect(self._save_phases)
        
        action_layout.addStretch()
        action_layout.addWidget(self.btn_validate)
        action_layout.addWidget(self.btn_save)
        
        # Assemble
        layout.addWidget(count_group)
        layout.addWidget(matrix_group)
        layout.addWidget(timing_group)
        layout.addWidget(preview_group)
        layout.addLayout(action_layout)
        
        # Initialize tables
        self._rebuild_matrix()
    
    def _rebuild_matrix(self):
        """Rebuild phase matrix when phase count changes"""
        self.num_phases = self.phase_count_spin.value()
        
        # Movements (12 typical movements for 4-leg intersection)
        movements = [
            "North-Through", "North-Right", "North-Left",
            "South-Through", "South-Right", "South-Left",
            "East-Through", "East-Right", "East-Left",
            "West-Through", "West-Right", "West-Left",
        ]
        
        # Set up table
        self.phase_matrix.clear()
        self.phase_matrix.setRowCount(len(movements))
        self.phase_matrix.setColumnCount(self.num_phases + 1)  # +1 for movement label
        
        # Headers
        headers = ["Gerakan"] + [f"Fase {i+1}" for i in range(self.num_phases)]
        self.phase_matrix.setHorizontalHeaderLabels(headers)
        self.phase_matrix.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        
        # Populate rows
        for row, movement in enumerate(movements):
            # Column 0: Movement label (read-only)
            label_item = QTableWidgetItem(movement)
            label_item.setFlags(label_item.flags() & ~Qt.ItemIsEditable)
            self.phase_matrix.setItem(row, 0, label_item)
            
            # Columns 1+: Checkboxes for phase assignment
            for col in range(1, self.num_phases + 1):
                checkbox_item = QTableWidgetItem()
                checkbox_item.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
                checkbox_item.setCheckState(Qt.Unchecked)
                self.phase_matrix.setItem(row, col, checkbox_item)
        
        # Rebuild timing table to match phase count
        self._rebuild_timing_table()
        
        # Connect to preview update
        self.phase_matrix.itemChanged.connect(self._update_preview)
    
    def _rebuild_timing_table(self):
        """Rebuild timing table when phase count changes"""
        self.timing_table.setRowCount(self.num_phases)
        
        for row in range(self.num_phases):
            # Phase number (read-only)
            phase_item = QTableWidgetItem(f"Fase {row+1}")
            phase_item.setFlags(phase_item.flags() & ~Qt.ItemIsEditable)
            self.timing_table.setItem(row, 0, phase_item)
            
            # Green time (default 30s)
            green_item = QTableWidgetItem("30")
            self.timing_table.setItem(row, 1, green_item)
            
            # Yellow time (default 3s)
            yellow_item = QTableWidgetItem("3")
            self.timing_table.setItem(row, 2, yellow_item)
            
            # All-red time (default 2s)
            red_item = QTableWidgetItem("2")
            self.timing_table.setItem(row, 3, red_item)
    
    def _update_preview(self):
        """Update preview text showing current configuration"""
        preview = []
        
        for col in range(1, self.num_phases + 1):
            phase_movements = []
            for row in range(self.phase_matrix.rowCount()):
                checkbox = self.phase_matrix.item(row, col)
                if checkbox.checkState() == Qt.Checked:
                    movement = self.phase_matrix.item(row, 0).text()
                    phase_movements.append(movement)
            
            if phase_movements:
                preview.append(f"<b>Fase {col}:</b> {', '.join(phase_movements)}")
            else:
                preview.append(f"<b>Fase {col}:</b> <i>(Kosong)</i>")
        
        # Calculate total cycle time
        total_cycle = 0
        for row in range(self.timing_table.rowCount()):
            try:
                green = float(self.timing_table.item(row, 1).text())
                yellow = float(self.timing_table.item(row, 2).text())
                red = float(self.timing_table.item(row, 3).text())
                total_cycle += green + yellow + red
            except (ValueError, AttributeError):
                pass
        
        preview.append(f"<br><b>Waktu Siklus Total:</b> {total_cycle:.0f} detik")
        
        self.preview_text.setHtml("<br>".join(preview))
    
    def _validate_conflicts(self):
        """Check for conflicting movements in same phase"""
        conflicts_found = []
        
        for col in range(1, self.num_phases + 1):
            # Get all movements in this phase
            phase_movements = []
            for row in range(self.phase_matrix.rowCount()):
                checkbox = self.phase_matrix.item(row, col)
                if checkbox.checkState() == Qt.Checked:
                    movement = self.phase_matrix.item(row, 0).text()
                    phase_movements.append(movement)
            
            # Check for conflicts between movements in this phase
            for i, mov1 in enumerate(phase_movements):
                for mov2 in phase_movements[i+1:]:
                    # Check both directions of conflict
                    if self.CONFLICTS.get((mov1, mov2)) or self.CONFLICTS.get((mov2, mov1)):
                        conflicts_found.append(f"Fase {col}: {mov1} ⚔️ {mov2}")
        
        # Display results
        if conflicts_found:
            QMessageBox.warning(
                self,
                "Konflik Terdeteksi",
                f"<b>Ditemukan {len(conflicts_found)} konflik:</b><br><br>" +
                "<br>".join(conflicts_found) +
                "<br><br><i>Perbaiki sebelum menyimpan.</i>"
            )
        else:
            QMessageBox.information(
                self,
                "Validasi Sukses",
                "✅ Tidak ada konflik terdeteksi. Konfigurasi aman!"
            )
    
    def _save_phases(self):
        """Save phase configuration to database"""
        # For Demo/Validation, allow proceed without intersection_id checking if likely standalone
        target_id = self.intersection_id
        if not target_id:
             try:
                 session = get_session()
                 from od_matrix_app.database.apill.intersection_models import Intersection
                 first = session.query(Intersection).first()
                 session.close()
                 if first:
                     target_id = first.id
                 else:
                     QMessageBox.warning(self, "Error", "Belum ada data simpang! Buat data inventarisasi dulu.")
                     return
             except:
                  QMessageBox.warning(self, "Error", "DB Error.")
                  return

        # Validate first
        self._validate_conflicts()
        
        try:
            session = get_session()
            repo = PhaseRepository(session)
            
            # Delete existing phases (if any)
            existing = repo.get_phases_for_intersection(target_id)
            for phase in existing:
                repo.delete_phase(phase.id)
            
            # Create new phases
            for col in range(1, self.num_phases + 1):
                # Get timing
                green = float(self.timing_table.item(col-1, 1).text())
                yellow = float(self.timing_table.item(col-1, 2).text())
                red = float(self.timing_table.item(col-1, 3).text())
                
                # Create phase
                phase = SignalPhase(
                    intersection_id=target_id,
                    phase_number=col,
                    green_time=green,
                    yellow_time=yellow,
                    all_red_time=red
                )
                
                # Get movements for this phase
                for row in range(self.phase_matrix.rowCount()):
                    checkbox = self.phase_matrix.item(row, col)
                    if checkbox.checkState() == Qt.Checked:
                        movement_label = self.phase_matrix.item(row, 0).text()
                        approach, movement_type = movement_label.split('-')
                        
                        phase_movement = PhaseMovement(
                            approach_direction=approach,
                            movement_type=movement_type.upper() # Ensure enum match
                        )
                        
                        phase.phase_movements.append(phase_movement)
                
                repo.create_phase(phase)
            
            QMessageBox.information(self, "Sukses", "Pengaturan sinyal berhasil disimpan!")
            session.close()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menyimpan:\\n{str(e)}")
    
    def set_intersection(self, intersection_id):
        """Called by parent when user selects intersection"""
        self.intersection_id = intersection_id
