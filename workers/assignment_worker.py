from PyQt6.QtCore import QThread, pyqtSignal
from typing import Dict
from od_matrix_app.services.assignment_service import AssignmentService

class AssignmentWorker(QThread):
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    
    def __init__(self, project_id: int, od_matrix_id: int, params: Dict = None):
        super().__init__()
        self.project_id = project_id
        self.od_matrix_id = od_matrix_id
        self.params = params or {}
        self.service = AssignmentService()
        
    def run(self):
        try:
            method = self.params.get('method', 'aon')
            if method == 'ue':
                results = self.service.run_ue_assignment(
                    self.project_id, 
                    self.od_matrix_id,
                    peak_hour_factor=self.params.get('peak_factor'),
                    max_iterations=self.params.get('max_iterations', 100),
                    gap_tolerance=self.params.get('tolerance', 0.0001)
                )
            else:
                results = self.service.run_assignment(self.project_id, self.od_matrix_id)
            self.finished.emit(results)
        except Exception as e:
            self.error.emit(str(e))
