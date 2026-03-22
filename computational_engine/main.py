"""
main.py
Application entry point with migration check.
"""

import logging
from database.base import init_database
from database.migration_manager import ensure_database_up_to_date

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main():
    """Application entry point."""
    db_path = "od_matrix.db"
    db_url = f"sqlite:///{db_path}"

    # Ensure database schema is current
    try:
        ensure_database_up_to_date(db_url)
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        return

    # Initialize database connection
    init_database(db_path)

    # Start application
    logger.info("Starting OD Matrix Estimation Application...")
    # ... rest of application startup


if __name__ == "__main__":
    main()
