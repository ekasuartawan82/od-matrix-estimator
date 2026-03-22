"""
Launch Script for OD Matrix Correction Application
==================================================

This script sets up the environment and launches the main window.
It ensures that the database is initialized and dependencies are checked.
"""

import sys
import logging
from pathlib import Path

# Add project root to path
root_dir = Path(__file__).parent.resolve()
sys.path.append(str(root_dir))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("od_matrix_app.log")
    ]
)
logger = logging.getLogger("Launcher")

def check_dependencies():
    """Verify critical dependencies are installed."""
    try:
        import PyQt6
        import matplotlib
        import networkx
        import sqlalchemy
        import pandas
        import openpyxl
        logger.info("✓ Dependencies verified.")
        return True
    except ImportError as e:
        logger.error(f"Missing dependency: {e}")
        print(f"\nCRITICAL ERROR: Missing dependency - {e}")
        print("Please run: pip install -r requirements.txt")
        return False

def init_db():
    """Initialize database and ensure tables exist."""
    try:
        from od_matrix_app.database.base import init_database, db_manager
        # Use production database file
        db_path = "od_matrix.db"
        init_database(f"sqlite:///{db_path}")
        db_manager.create_tables()
        logger.info(f"✓ Database initialized at {db_path}")
        return True
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        return False

def main():
    logger.info("Starting OD Matrix Correction App...")
    
    if not check_dependencies():
        sys.exit(1)
        
    if not init_db():
        sys.exit(1)
        
    try:
        from od_matrix_app.main import main as app_main
        app_main()
    except Exception as e:
        logger.exception("Application crashed")
        sys.exit(1)

if __name__ == "__main__":
    main()
