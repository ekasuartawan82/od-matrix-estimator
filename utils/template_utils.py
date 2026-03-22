
"""
Template Utils
==============

Helper functions for exporting Excel templates to user-specified locations.
"""

import os
import shutil
from PyQt6.QtWidgets import QFileDialog, QMessageBox
import logging

logger = logging.getLogger(__name__)

# Map template types to filenames in the format_data directory
TEMPLATE_MAP = {
    'zone': 'format_zones.xlsx',
    'network': 'format_network.xlsx',
    'distance': 'format_distance.xlsx',
    'counts': 'format_counts.xlsx'
}

def export_template(parent_widget, template_type: str):
    """
    Export a specific Excel template to a location chosen by the user.

    Args:
        parent_widget: The parent Qt widget (for dialogs).
        template_type: One of 'zone', 'network', 'distance', 'counts'.
    """
    if template_type not in TEMPLATE_MAP:
        logger.error(f"Unknown template type: {template_type}")
        return

    filename = TEMPLATE_MAP[template_type]
    
    # Assume 'format_data' is in the project root.
    # We need to find the absolute path relative to the app execution or package.
    # Trying to resolve relative to the current working directory first, 
    # as the app is usually run from project root.
    
    # Check current working directory
    source_path = os.path.abspath(os.path.join("format_data", filename))
    
    if not os.path.exists(source_path):
        # Fallback: Try to find relative to this file (if running installed)
        # This assumes structure: .../od_matrix_app/utils/template_utils.py
        # and format_data is at .../format_data
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        source_path = os.path.join(base_dir, "format_data", filename)

    if not os.path.exists(source_path):
        QMessageBox.critical(
            parent_widget,
            "Template Missing",
            f"Could not find template file:\n{filename}\n\nExpected at: {source_path}"
        )
        return

    # Ask user where to save
    save_path, _ = QFileDialog.getSaveFileName(
        parent_widget,
        f"Save {template_type.capitalize()} Template",
        filename,
        "Excel Files (*.xlsx)"
    )

    if not save_path:
        return

    try:
        shutil.copy2(source_path, save_path)
        QMessageBox.information(
            parent_widget,
            "Success",
            f"Template saved to:\n{save_path}"
        )
    except Exception as e:
        logger.error(f"Failed to copy template: {e}", exc_info=True)
        QMessageBox.critical(
            parent_widget,
            "Error",
            f"Failed to save template:\n{str(e)}"
        )
