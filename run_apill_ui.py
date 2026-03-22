import sys
import os
from PySide6.QtWidgets import QApplication

# Add project root to path
sys.path.append(os.getcwd())

from od_matrix_app.ui.apill.main_window import APillMainWindow

def main():
    app = QApplication(sys.argv)
    
    # For Week 2 development, we launch APILL window directly
    from od_matrix_app.database.base import init_database, db_manager
    init_database()
    db_manager.create_tables()
    
    window = APillMainWindow()
    window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
