import sys
import os
from PyQt6.QtWidgets import QApplication
from od_matrix_app.ui.main_window import MainWindow
from od_matrix_app.database.base import init_database, db_manager

def main():
    """Main entry point for the application."""
    from pathlib import Path
    
    # Priority: Local DB (Dev) > User Data DB (Prod)
    cwd_db = Path("od_matrix.db")
    if cwd_db.exists():
         db_path = cwd_db.resolve()
         print(f"Using Local Database: {db_path}")
    else:
         user_data_dir = Path.home() / ".od_matrix_estimator"
         user_data_dir.mkdir(parents=True, exist_ok=True)
         db_path = user_data_dir / "od_matrix.db"
         print(f"Using User Database: {db_path}")
    
    # Initialize DB with absolute path
    init_database(f"sqlite:///{db_path}")
    
    # Ensure tables exist
    import od_matrix_app.database.models  # Register models
    db_manager.create_tables()
    
    app = QApplication(sys.argv)
    app.setApplicationName("OD Matrix Correction")
    app.setOrganizationName("MagelangProject")

    # Set Application Icon (for Dock/Taskbar)
    from PyQt6.QtGui import QIcon
    from od_matrix_app.utils import get_resource_path
    
    icon_path = get_resource_path("od_matrix_app/resources/icon.png")
    
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
