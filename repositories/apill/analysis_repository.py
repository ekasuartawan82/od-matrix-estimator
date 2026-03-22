"""
APILL Module - Analysis Repository
Manages analysis results and integrates with StateManager.
"""
from typing import List, Optional
from sqlalchemy.orm import Session, joinedload
from uuid import UUID

from od_matrix_app.database.apill.analysis_models import (
    AnalysisResult, ApproachResult, CalculationStatus
)


class AnalysisRepository:
    """Repository for analysis results"""
    
    def __init__(self, session: Session):
        self.session = session
    
    # ===== CREATE =====
    
    def create_analysis(self, analysis: AnalysisResult) -> AnalysisResult:
        """Create new analysis result (status=DRAFT by default)"""
        self.session.add(analysis)
        self.session.commit()
        self.session.refresh(analysis)
        return analysis
    
    def add_approach_result(self, analysis_id: UUID, approach_result: ApproachResult) -> ApproachResult:
        """Add approach result to analysis"""
        approach_result.analysis_result_id = analysis_id
        self.session.add(approach_result)
        self.session.commit()
        self.session.refresh(approach_result)
        return approach_result
    
    # ===== READ =====
    
    def get_by_id(self, analysis_id: UUID, load_relationships: bool = False) -> Optional[AnalysisResult]:
        """Get analysis by ID"""
        query = self.session.query(AnalysisResult).filter_by(id=analysis_id)
        
        if load_relationships:
            query = query.options(
                joinedload(AnalysisResult.approach_results),
                joinedload(AnalysisResult.dependencies)
            )
        
        return query.first()
    
    def get_for_intersection(self, intersection_id: UUID) -> List[AnalysisResult]:
        """Get all analyses for an intersection"""
        return self.session.query(AnalysisResult).filter_by(
            intersection_id=intersection_id
        ).order_by(AnalysisResult.calculated_at.desc()).all()
    
    def get_by_status(self, status: CalculationStatus) -> List[AnalysisResult]:
        """Get all analyses with specific status"""
        return self.session.query(AnalysisResult).filter_by(
            calculation_status=status
        ).all()
    
    def get_latest_for_intersection(self, intersection_id: UUID, 
                                    volume_snapshot_id: UUID) -> Optional[AnalysisResult]:
        """Get most recent analysis for specific intersection + volume combination"""
        return self.session.query(AnalysisResult).filter_by(
            intersection_id=intersection_id,
            volume_snapshot_id=volume_snapshot_id
        ).order_by(AnalysisResult.calculated_at.desc()).first()
    
    # ===== UPDATE =====
    
    def update_analysis(self, analysis_id: UUID, **kwargs) -> AnalysisResult:
        """Update analysis properties"""
        analysis = self.get_by_id(analysis_id)
        if not analysis:
            raise ValueError(f"Analysis {analysis_id} not found")
        
        for key, value in kwargs.items():
            if hasattr(analysis, key):
                setattr(analysis, key, value)
        
        self.session.commit()
        self.session.refresh(analysis)
        return analysis
    
    # ===== DELETE =====
    
    def delete_analysis(self, analysis_id: UUID) -> bool:
        """Delete analysis (cascades to approach results, dependencies)"""
        analysis = self.get_by_id(analysis_id)
        if not analysis:
            return False
        
        # Check if LOCKED
        if analysis.calculation_status == CalculationStatus.LOCKED:
            raise ValueError("Cannot delete LOCKED analysis. Unlock first.")
        
        self.session.delete(analysis)
        self.session.commit()
        return True
    
    # ===== Query Helpers =====
    
    def count_by_status(self, intersection_id: UUID) -> dict:
        """Get count of analyses by status for an intersection"""
        from sqlalchemy import func
        
        counts = self.session.query(
            AnalysisResult.calculation_status,
            func.count(AnalysisResult.id)
        ).filter_by(
            intersection_id=intersection_id
        ).group_by(AnalysisResult.calculation_status).all()
        
        return {status.value: count for status, count in counts}
