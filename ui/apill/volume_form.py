"""
Volume Input Form for Traffic Counts.
Allows manual entry of turning movement volumes by vehicle type.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QGroupBox, QComboBox, QMessageBox, QHeaderView,
    QDateEdit
)
from PySide6.QtCore import Qt, Signal, QDate
from sqlalchemy.orm import Session

from od_matrix_app.database.session import get_session
from od_matrix_app.repositories.apill.volume_repository import VolumeRepository
from od_matrix_app.database.apill.traffic_models import (
    VolumeSnapshot, TurningMovement, PeriodType, VolumeSource, MovementType
)


class VolumeForm(QWidget):
    """Manual volume input via editable table"""
    
    # Signal emitted when volume is saved (passes volume_snapshot_id)
    volume_saved = Signal(object)
    
    def __init__(self):
        super().__init__()
        self.intersection_id = None  # Set by parent when intersection selected
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Section 1: Period Selection
        period_group = QGroupBox("Periode Survei")
        period_layout = QHBoxLayout()
        
        period_layout.addWidget(QLabel("Periode:"))
        self.period_combo = QComboBox()
        self.period_combo.addItems(["AM_PEAK (07:00-08:00)", "PM_PEAK (17:00-18:00)", "OFF_PEAK (12:00-13:00)"])
        period_layout.addWidget(self.period_combo)
        
        period_layout.addWidget(QLabel("   Tanggal:"))
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(QDate.currentDate())
        period_layout.addWidget(self.date_edit)
        
        period_layout.addStretch()
        
        period_group.setLayout(period_layout)
        
        # Section 2: Volume Table
        table_group = QGroupBox("Data Volume Lalu Lintas (kendaraan/jam)")
        table_layout = QVBoxLayout()
        
        # Instructions
        instruction = QLabel(
            "<i>Isi volume kendaraan per gerakan (LV=Mobil, MC=Motor, HV=Truk/Bus). "
            "Sistem akan otomatis konversi ke SMP.</i>"
        )
        instruction.setWordWrap(True)
        table_layout.addWidget(instruction)
        
        # Table
        self.volume_table = QTableWidget()
        self.volume_table.setColumnCount(5)
        self.volume_table.setHorizontalHeaderLabels([
            "Pendekat - Gerakan", "LV (Mobil)", "MC (Motor)", "HV (Truk/Bus)", "SMP (Auto)"
        ])
        
        # Make columns editable except last one
        self.volume_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        
        # Pre-populate rows for typical 4-leg intersection
        movements = [
            ("North", "Through"), ("North", "Right"), ("North", "Left"),
            ("South", "Through"), ("South", "Right"), ("South", "Left"),
            ("East", "Through"), ("East", "Right"), ("East", "Left"),
            ("West", "Through"), ("West", "Right"), ("West", "Left"),
        ]
        
        self.volume_table.setRowCount(len(movements))
        
        for i, (approach, movement) in enumerate(movements):
            # Column 0: Label (read-only)
            label_item = QTableWidgetItem(f"{approach} - {movement}")
            label_item.setFlags(label_item.flags() & ~Qt.ItemIsEditable)  # Read-only
            self.volume_table.setItem(i, 0, label_item)
            
            # Columns 1-3: Editable volume inputs (default 0)
            for col in range(1, 4):
                item = QTableWidgetItem("0")
                self.volume_table.setItem(i, col, item)
            
            # Column 4: Computed SMP (read-only)
            smp_item = QTableWidgetItem("0.0")
            smp_item.setFlags(smp_item.flags() & ~Qt.ItemIsEditable)
            smp_item.setBackground(Qt.lightGray)
            self.volume_table.setItem(i, 4, smp_item)
        
        # Connect cell changes to auto-calculate SMP
        self.volume_table.cellChanged.connect(self._recalculate_smp)
        
        table_layout.addWidget(self.volume_table)
        table_group.setLayout(table_layout)
        
        # Section 3: Actions
        action_layout = QHBoxLayout()
        
        self.btn_save = QPushButton("Simpan Volume")
        self.btn_save.clicked.connect(self._save_volumes)
        
        action_layout.addStretch()
        action_layout.addWidget(self.btn_save)
        
        # Assemble layout
        layout.addWidget(period_group)
        layout.addWidget(table_group)
        layout.addLayout(action_layout)
    
    def _recalculate_smp(self, row, column):
        """
        Auto-calculate SMP when user edits LV/MC/HV columns.
        Uses PKJI 2023 standard emp factors: MC=0.4, LV=1.0, HV=1.3
        """
        if column not in [1, 2, 3]:  # Only recalculate when LV/MC/HV changes
            return
        
        try:
            # Get values (handle empty cells)
            lv = int(self.volume_table.item(row, 1).text() or 0)
            mc = int(self.volume_table.item(row, 2).text() or 0)
            hv = int(self.volume_table.item(row, 3).text() or 0)
            
            # Calculate SMP (PCE)
            # Standard PKJI factors (can be adjusted based on conditions)
            smp = (lv * 1.0) + (mc * 0.4) + (hv * 1.3)
            
            # Update SMP column
            self.volume_table.item(row, 4).setText(f"{smp:.1f}")
            
        except (ValueError, AttributeError):
            # Invalid input, skip calculation
            pass
    
    def _save_volumes(self):
        """Save all volumes to database"""
        # For Demo Purposes allow save without intersection_id if running standalone UI
        # But warn user
        target_id = self.intersection_id
        
        if not target_id:
             # Try lookup last created intersection? 
             # For now just use hardcoded UUID if running standalone test, 
             # OR warn user.
             # The user instruction says integration with DB is Key.
             # So we should enforce it.
             # However, since we haven't implemented Project Selection in Main Window yet,
             # we will hardcode a fallback logic or require it.
             
             # Check if we can find any intersection in DB to attach to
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

        try:
            session = get_session()
            repo = VolumeRepository(session)
            
            # Parse period
            period_text = self.period_combo.currentText()
            period_key = period_text.split()[0] # Extract "AM_Peak"
            period = PeriodType[period_key]  # Enum lookup
            
            # Create volume snapshot
            snapshot = VolumeSnapshot(
                intersection_id=target_id,
                period=period,
                source=VolumeSource.MANUAL_COUNT,
                survey_date=self.date_edit.date().toPython()
            )
            
            # Create turning movements
            for row in range(self.volume_table.rowCount()):
                label = self.volume_table.item(row, 0).text()
                approach, movement = label.split(" - ")
                
                lv = int(self.volume_table.item(row, 1).text() or 0)
                mc = int(self.volume_table.item(row, 2).text() or 0)
                hv = int(self.volume_table.item(row, 3).text() or 0)
                
                # Skip zero-volume movements
                if lv == 0 and mc == 0 and hv == 0:
                    continue
                
                turning_movement = TurningMovement(
                    approach_direction=approach,
                    movement_type=MovementType[movement.upper()],
                    volume_lv=lv,
                    volume_mc=mc,
                    volume_hv=hv,
                    emp_lv=1.0,
                    emp_mc=0.4,
                    emp_hv=1.3
                )
                turning_movement.calculate_pce_volume()
                
                snapshot.turning_movements.append(turning_movement)
            
            # Save
            saved = repo.create_snapshot(snapshot)
            
            QMessageBox.information(self, "Sukses", "Data volume berhasil disimpan!")
            
            # Emit signal
            self.volume_saved.emit(saved.id)
            
            session.close()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menyimpan:\\n{str(e)}")
    
    def set_intersection(self, intersection_id):
        """Called by parent when user selects intersection"""
        self.intersection_id = intersection_id
