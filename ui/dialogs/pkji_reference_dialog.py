"""
PKJI 2023 Reference Dialog.
Displays reference tables for Friction Class and City Size.
"""
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QTextBrowser, QPushButton, QDialogButtonBox

class PKJIReferenceDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("PKJI 2023 Reference Tables")
        self.setMinimumSize(600, 500)
        
        layout = QVBoxLayout(self)
        
        self.text_browser = QTextBrowser()
        self.text_browser.setHtml(self._get_reference_html())
        layout.addWidget(self.text_browser)
        
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.accept)
        layout.addWidget(buttons)
        
    def _get_reference_html(self) -> str:
        """Return HTML content for reference tables."""
        return """
        <h2>PKJI 2023 Guidelines</h2>
        
        <h3>Table 4-1: Base Capacity (C0)</h3>
        <table border="1" cellspacing="0" cellpadding="5">
            <tr bgcolor="#f0f0f0"><th>Road Type</th><th>C0 (smp/jam)</th><th>Note</th></tr>
            <tr><td>4/2-T, 6/2-T, 8/2-T</td><td>1700</td><td>Per Lane</td></tr>
            <tr><td>One-Way (1/1, 2/1, 3/1)</td><td>1700</td><td>Per Lane</td></tr>
            <tr><td>2/2-TT (Undivided)</td><td>2800</td><td>Total Both Directions</td></tr>
        </table>
        
        <h3>Table 4-9: Side Friction Class (KHS)</h3>
        <table border="1" cellspacing="0" cellpadding="5">
            <tr bgcolor="#f0f0f0"><th>Code</th><th>Class</th><th>Events/Hour</th><th>Description</th></tr>
            <tr><td><b>SR</b></td><td>Sangat Rendah</td><td>&lt; 100</td><td>Permukiman, pertanian, akses terbatas</td></tr>
            <tr><td><b>R</b></td><td>Rendah</td><td>100 - 299</td><td>Permukiman, beberapa angkot</td></tr>
            <tr><td><b>S</b></td><td>Sedang</td><td>300 - 499</td><td>Industri, toko sisi jalan</td></tr>
            <tr><td><b>T</b></td><td>Tinggi</td><td>500 - 899</td><td>Komersial, aktivitas sisi jalan tinggi</td></tr>
            <tr><td><b>ST</b></td><td>Sangat Tinggi</td><td>&gt; 900</td><td>Pasar sisi jalan, komersial padat</td></tr>
        </table>
        
        <h3>Table 4-7: City Size Factor (FCUK)</h3>
        <table border="1" cellspacing="0" cellpadding="5">
            <tr bgcolor="#f0f0f0"><th>Population (Million)</th><th>Size</th><th>FCUK</th></tr>
            <tr><td>&lt; 0.1</td><td>Sangat Kecil</td><td>0.86</td></tr>
            <tr><td>0.1 - 0.5</td><td>Kecil</td><td>0.90</td></tr>
            <tr><td>0.5 - 1.0</td><td>Sedang</td><td>0.94</td></tr>
            <tr><td>1.0 - 3.0</td><td>Besar</td><td>1.00</td></tr>
            <tr><td>&gt; 3.0</td><td>Sangat Besar</td><td>1.04</td></tr>
        </table>
        
        <p><i>Note: Capacity C = C0 × FCLJ × FCPA × FCHS × FCUK</i></p>
        """
