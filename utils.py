import sys
import os
from pathlib import Path

def get_resource_path(relative_path: str) -> str:
    """
    Get absolute path to resource, works for dev and for PyInstaller.
    
    Args:
        relative_path: Path relative to the application root (e.g. 'od_matrix_app/resources/icon.png')
        
    Returns:
        Absolute path string
    """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        # Normal dev environment
        # Assumption: This utils.py is in od_matrix_app/
        # So root is one level up
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    return os.path.join(base_path, relative_path)
