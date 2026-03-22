class ExportError(Exception):
    """Base class for export-related errors."""
    pass

class DataCorruptionError(ExportError):
    """Raised when data structure (e.g. Matrix) is invalid or corrupted."""
    pass
