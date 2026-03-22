"""
Adapter module to support imports from `od_matrix_app.database.session`.
Redirects to `od_matrix_app.database.base`.
"""
from .base import get_session, get_db, init_database
