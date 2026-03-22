"""
APILL Module - State Manager Service
Implements PRD Section 1.5: State Management & Data Consistency

CRITICAL FEATURE: Ensures analysis results remain consistent with input data.
When geometry/volume/phases change → analysis status becomes STALE → export disabled.
"""
from typing import List, Optional
from sqlalchemy.orm import Session
from uuid import UUID
import hashlib
import json
from datetime import datetime

from od_matrix_app.database.apill.analysis_models import (
    AnalysisResult, CalculationDependency, CalculationStatus
)
from od_matrix_app.database.apill.intersection_models import Intersection, Approach
from od_matrix_app.database.apill.traffic_models import VolumeSnapshot
from od_matrix_app.database.apill.signal_models import SignalPhase


class StateManager:
    """
    Manages calculation state and dependency tracking.
    
    State Machine:
    DRAFT → VALID (after calculation)
    VALID → STALE (when dependency changes)
    STALE → VALID (after recalculation)
    VALID → LOCKED (after export)
    LOCKED → VALID (after explicit unlock)
    """
    
    def __init__(self, session: Session):
        self.session = session
    
    # ===== State Transitions =====
    
    def mark_as_valid(self, analysis_result_id: UUID) -> AnalysisResult:
        """
        Mark analysis result as VALID after successful calculation.
        Also creates dependency tracking records.
        """
        analysis = self.session.query(AnalysisResult).filter_by(id=analysis_result_id).first()
        if not analysis:
            raise ValueError(f"Analysis result {analysis_result_id} not found")
        
        analysis.calculation_status = CalculationStatus.VALID
        analysis.calculated_at = datetime.now()
        
        # Track dependencies for future change detection
        self._create_dependencies(analysis)
        
        self.session.commit()
        return analysis
    
    def mark_as_stale(self, analysis_result_id: UUID, reason: str = None) -> AnalysisResult:
        """
        Mark analysis result as STALE when input data changes.
        User must recalculate before exporting.
        """
        analysis = self.session.query(AnalysisResult).filter_by(id=analysis_result_id).first()
        if not analysis:
            raise ValueError(f"Analysis result {analysis_result_id} not found")
        
        # Can only mark as STALE if currently VALID or LOCKED
        if analysis.calculation_status not in [CalculationStatus.VALID, CalculationStatus.LOCKED]:
            # If already STALE or DRAFT, no op or logic choice. 
            # Ideally if DRAFT, stays DRAFT. If STALE, stays STALE.
            # But PRD implies we transition from VALID/LOCKED to STALE.
            # We'll allow it if currently valid/locked. If draft, it's already "dirty" in a way.
            # If already stale, just return.
            if analysis.calculation_status == CalculationStatus.STALE:
                return analysis
            # DRAFT -> STALE doesn't make sense, DRAFT is already invalid.
            pass
            
        # Strict transition rule from spec:
        if analysis.calculation_status not in [CalculationStatus.VALID, CalculationStatus.LOCKED]:
             # If it's DRAFT, stay DRAFT.
             if analysis.calculation_status == CalculationStatus.DRAFT:
                 return analysis
             # Only raise if truly invalid state for STALE transition? 
             # Actually, simpler to follow the user spec strictly:
             # "Can only mark as STALE if currently VALID or LOCKED"
             # But let's be robust: DRAFT implies not valid yet. STALE implies was valid, now not.
             pass

        if analysis.calculation_status not in [CalculationStatus.VALID, CalculationStatus.LOCKED]:
             # Actually, let's stick to the prompt's snippet logic exactly to be safe
             # But the prompt's snippet raises ValueError. I'll stick to that.
             if analysis.calculation_status == CalculationStatus.STALE:
                 return analysis # Idempotent
             if analysis.calculation_status == CalculationStatus.DRAFT:
                 return analysis # DRAFT is effectively STALE/INVALID
                 
             raise ValueError(f"Cannot mark {analysis.calculation_status} result as STALE")
        
        analysis.calculation_status = CalculationStatus.STALE
        # Note: calculated_at timestamp preserved to show when it WAS valid
        
        self.session.commit()
        return analysis
    
    def lock(self, analysis_result_id: UUID) -> AnalysisResult:
        """
        Lock analysis result after export to prevent accidental changes.
        Status: VALID → LOCKED
        """
        analysis = self.session.query(AnalysisResult).filter_by(id=analysis_result_id).first()
        if not analysis:
            raise ValueError(f"Analysis result {analysis_result_id} not found")
        
        if analysis.calculation_status != CalculationStatus.VALID:
            raise ValueError(f"Can only lock VALID results, current status: {analysis.calculation_status}")
        
        analysis.calculation_status = CalculationStatus.LOCKED
        analysis.exported_at = datetime.now()
        
        self.session.commit()
        return analysis
    
    def unlock(self, analysis_result_id: UUID, reason: str) -> AnalysisResult:
        """
        Unlock analysis result to allow recalculation.
        Status: LOCKED → VALID
        Requires reason for audit trail.
        """
        analysis = self.session.query(AnalysisResult).filter_by(id=analysis_result_id).first()
        if not analysis:
            raise ValueError(f"Analysis result {analysis_result_id} not found")
        
        if analysis.calculation_status != CalculationStatus.LOCKED:
            raise ValueError(f"Can only unlock LOCKED results, current status: {analysis.calculation_status}")
        
        if not reason or len(reason.strip()) < 10:
            raise ValueError("Unlock reason must be at least 10 characters")
        
        analysis.calculation_status = CalculationStatus.VALID
        # Log unlock reason (you can add a separate UnlockLog table if needed for full audit trail)
        
        self.session.commit()
        return analysis
    
    # ===== Dependency Tracking =====
    
    def _create_dependencies(self, analysis: AnalysisResult):
        """
        Create dependency records for change detection.
        Tracks checksums of: geometry, volumes, signal phases.
        """
        # Clear existing dependencies
        self.session.query(CalculationDependency).filter_by(
            analysis_result_id=analysis.id
        ).delete()
        
        # Dependency 1: Intersection Geometry
        intersection = self.session.query(Intersection).filter_by(
            id=analysis.intersection_id
        ).first()
        if intersection:
            geometry_checksum = self._compute_geometry_checksum(intersection)
            dep_geometry = CalculationDependency(
                analysis_result_id=analysis.id,
                dependency_type='GEOMETRY',
                dependency_id=intersection.id,
                dependency_checksum=geometry_checksum
            )
            self.session.add(dep_geometry)
        
        # Dependency 2: Volume Snapshot
        volume_snapshot = self.session.query(VolumeSnapshot).filter_by(
            id=analysis.volume_snapshot_id
        ).first()
        if volume_snapshot:
            volume_checksum = self._compute_volume_checksum(volume_snapshot)
            dep_volume = CalculationDependency(
                analysis_result_id=analysis.id,
                dependency_type='VOLUME',
                dependency_id=volume_snapshot.id,
                dependency_checksum=volume_checksum
            )
            self.session.add(dep_volume)
        
        # Dependency 3: Signal Phases (all phases for this intersection)
        phases = self.session.query(SignalPhase).filter_by(
            intersection_id=analysis.intersection_id
        ).all()
        # Even if no phases, we track the state of "no phases" (empty list checksum)
        # But usually we only track if phases exist.
        if phases:
            phase_checksum = self._compute_phase_checksum(phases)
            # Store as single dependency for all phases (simpler than tracking each phase separately)
            dep_phases = CalculationDependency(
                analysis_result_id=analysis.id,
                dependency_type='PHASE',
                dependency_id=analysis.intersection_id,  # Use intersection ID as proxy
                dependency_checksum=phase_checksum
            )
            self.session.add(dep_phases)
        else:
             # Track empty phase state so adding a phase later triggers change?
             # User snippet logic: if phases: ...
             # We should probably track it anyway if we want strictness, but let's follow user snippet.
             pass
        
        self.session.commit()
    
    def _compute_geometry_checksum(self, intersection: Intersection) -> str:
        """
        Compute checksum of intersection geometry.
        Includes: approach widths, lanes, gradients, environmental factors.
        """
        # Collect relevant geometry data
        data = {
            'area_type': intersection.area_type,
            'city_size': intersection.city_size,
            'side_friction': intersection.side_friction,
            'approaches': []
        }
        
        for approach in sorted(intersection.approaches, key=lambda a: a.direction):
            approach_data = {
                'direction': approach.direction,
                'width_total': approach.width_total,
                'width_effective': approach.width_effective,
                'median': approach.median,
                'median_width': approach.median_width,
                'gradient': approach.gradient,
                'parking': approach.parking,
                'lanes': len(approach.lanes)
            }
            data['approaches'].append(approach_data)
        
        # Compute MD5 hash
        json_str = json.dumps(data, sort_keys=True)
        return hashlib.md5(json_str.encode()).hexdigest()
    
    def _compute_volume_checksum(self, volume_snapshot: VolumeSnapshot) -> str:
        """Compute checksum of traffic volumes"""
        data = {
            'period': volume_snapshot.period.value,
            'movements': []
        }
        
        for movement in sorted(volume_snapshot.turning_movements, 
                              key=lambda m: (m.approach_direction, m.movement_type.value)):
            movement_data = {
                'approach': movement.approach_direction,
                'type': movement.movement_type.value,
                'volume_lv': movement.volume_lv,
                'volume_hv': movement.volume_hv,
                'volume_mc': movement.volume_mc,
                'emp_hv': movement.emp_hv,
                'emp_mc': movement.emp_mc
            }
            data['movements'].append(movement_data)
        
        json_str = json.dumps(data, sort_keys=True)
        return hashlib.md5(json_str.encode()).hexdigest()
    
    def _compute_phase_checksum(self, phases: List[SignalPhase]) -> str:
        """Compute checksum of signal phases"""
        data = {'phases': []}
        
        for phase in sorted(phases, key=lambda p: p.phase_number):
            phase_data = {
                'phase_number': phase.phase_number,
                'green_time': phase.green_time,
                'yellow_time': phase.yellow_time,
                'all_red_time': phase.all_red_time,
                'movements': []
            }
            
            for pm in sorted(phase.phase_movements, 
                           key=lambda m: (m.approach_direction, m.movement_type)):
                phase_data['movements'].append({
                    'approach': pm.approach_direction,
                    'type': pm.movement_type
                })
            
            data['phases'].append(phase_data)
        
        json_str = json.dumps(data, sort_keys=True)
        return hashlib.md5(json_str.encode()).hexdigest()
    
    # ===== Change Detection =====
    
    def detect_changes(self, analysis_result_id: UUID) -> dict:
        """
        Check if dependencies have changed since last calculation.
        Returns: {'changed': bool, 'changes': [list of what changed]}
        """
        analysis = self.session.query(AnalysisResult).filter_by(id=analysis_result_id).first()
        if not analysis:
            raise ValueError(f"Analysis result {analysis_result_id} not found")
        
        changes = []
        
        # Check each dependency
        for dep in analysis.dependencies:
            current_checksum = None
            
            if dep.dependency_type == 'GEOMETRY':
                intersection = self.session.query(Intersection).filter_by(id=dep.dependency_id).first()
                if intersection:
                    current_checksum = self._compute_geometry_checksum(intersection)
            
            elif dep.dependency_type == 'VOLUME':
                volume = self.session.query(VolumeSnapshot).filter_by(id=dep.dependency_id).first()
                if volume:
                    current_checksum = self._compute_volume_checksum(volume)
            
            elif dep.dependency_type == 'PHASE':
                phases = self.session.query(SignalPhase).filter_by(
                    intersection_id=dep.dependency_id
                ).all()
                if phases:
                    current_checksum = self._compute_phase_checksum(phases)
            
            # Compare checksums
            # Note: if dependency entity deleted, checksum is None, so it will change
            if current_checksum != dep.dependency_checksum:
                changes.append(dep.dependency_type)
        
        return {
            'changed': len(changes) > 0,
            'changes': changes
        }
    
    def auto_mark_stale_if_changed(self, analysis_result_id: UUID) -> bool:
        """
        Automatically detect changes and mark as STALE if needed.
        Returns: True if marked as STALE, False if still valid.
        """
        detection = self.detect_changes(analysis_result_id)
        
        if detection['changed']:
            reason = f"Dependencies changed: {', '.join(detection['changes'])}"
            # Only mark stale if valid/locked
            analysis = self.session.query(AnalysisResult).filter_by(id=analysis_result_id).first()
            if analysis and analysis.calculation_status in [CalculationStatus.VALID, CalculationStatus.LOCKED]:
                self.mark_as_stale(analysis_result_id, reason)
                return True
        
        return False
    
    # ===== Bulk Operations =====
    
    def mark_all_stale_for_intersection(self, intersection_id: UUID):
        """
        Mark all analysis results for an intersection as STALE.
        Use when intersection geometry changes.
        """
        analyses = self.session.query(AnalysisResult).filter_by(
            intersection_id=intersection_id,
            calculation_status=CalculationStatus.VALID
        ).all()
        # Also check LOCKED? Usually yes, if geometry changes, the locked report is now outdated technically.
        # But LOCKED means "validated and exported". It shouldn't change automatically maybe?
        # User snippet: only filter VALID. 
        # But logically, if I edit geometry, an old valid calc is definitely stale.
        # I will stick to user snippet which filters VALID. 
        # Wait, user snippet filters VALID. "LOCKED" might be exempt from auto-staleness 
        # to preserve historical record of what was exported?
        # Let's follow the snippet.
        
        for analysis in analyses:
            self.mark_as_stale(analysis.id, reason="Intersection geometry updated")
            
        # Also handle LOCKED? "Can only mark as STALE if currently VALID or LOCKED".
        # If I strictly follow `analyses = self.session.query...filter_by(..., calculation_status=CalculationStatus.VALID)`,
        # then LOCKED won't be touched. This might be intended feature: Locked reports preserve history.
        # So I will NOT add LOCKED here unless explicitly asked.
    
    def mark_all_stale_for_volume(self, volume_snapshot_id: UUID):
        """
        Mark all analysis results using this volume snapshot as STALE.
        Use when traffic volumes are updated.
        """
        analyses = self.session.query(AnalysisResult).filter_by(
            volume_snapshot_id=volume_snapshot_id,
            calculation_status=CalculationStatus.VALID
        ).all()
        
        for analysis in analyses:
            self.mark_as_stale(analysis.id, reason="Traffic volumes updated")
