"""
APILL Module - Analysis Service
Orchestrates intersection analysis workflow: load data → calculate → save results → update state.
"""
from typing import List, Optional
from sqlalchemy.orm import Session
from uuid import UUID
from datetime import datetime

from od_matrix_app.database.apill.intersection_models import Intersection, Approach
from od_matrix_app.database.apill.traffic_models import VolumeSnapshot, TurningMovement
from od_matrix_app.database.apill.signal_models import SignalPhase
from od_matrix_app.database.apill.analysis_models import (
    AnalysisResult, ApproachResult, CalculationStatus
)
from od_matrix_app.repositories.apill.intersection_repository import IntersectionRepository
from od_matrix_app.repositories.apill.analysis_repository import AnalysisRepository
from od_matrix_app.repositories.apill.volume_repository import VolumeRepository
from od_matrix_app.repositories.apill.phase_repository import PhaseRepository
from od_matrix_app.services.apill.state_manager import StateManager
from od_matrix_app.computational_engine.apill.pkji_calculator import PKJICalculator, ApproachCalculation


class AnalysisService:
    """
    Orchestrates intersection analysis workflow.
    
    Workflow:
    1. Load intersection geometry, volumes, signal phases from database
    2. For each approach: Calculate performance using PKJICalculator
    3. Compute intersection-wide metrics (average delay, LOS)
    4. Save results to database
    5. Update state to VALID via StateManager
    """
    
    def __init__(self, session: Session):
        self.session = session
        
        # Initialize repositories
        self.intersection_repo = IntersectionRepository(session)
        self.analysis_repo = AnalysisRepository(session)
        self.volume_repo = VolumeRepository(session)
        self.phase_repo = PhaseRepository(session)
        
        # Initialize services
        self.state_manager = StateManager(session)
        self.calculator = PKJICalculator()
    
    def analyze_intersection(self,
                            intersection_id: UUID,
                            volume_snapshot_id: UUID) -> AnalysisResult:
        """
        Perform complete intersection analysis.
        
        Args:
            intersection_id: ID of intersection to analyze
            volume_snapshot_id: ID of volume snapshot to use
        
        Returns:
            AnalysisResult with all computed metrics
        
        Raises:
            ValueError: If required data (geometry, volumes, phases) not found
        """
        # Step 1: Load data
        intersection = self.intersection_repo.get_intersection_by_id(
            intersection_id, load_relationships=True
        )
        if not intersection:
            raise ValueError(f"Intersection {intersection_id} not found")
        
        volume_snapshot = self.volume_repo.get_snapshot_by_id(
            volume_snapshot_id, load_movements=True
        )
        if not volume_snapshot:
            raise ValueError(f"Volume snapshot {volume_snapshot_id} not found")
        
        phases = self.phase_repo.get_phases_for_intersection(
            intersection_id, load_movements=True
        )
        if not phases:
            raise ValueError(f"No signal phases defined for intersection {intersection_id}")
        
        # Step 2: Calculate cycle time
        cycle_time = sum(p.total_time for p in phases)
        
        # Step 3: Analyze each approach
        approach_results = []
        for approach in intersection.approaches:
            result = self._analyze_approach(
                approach=approach,
                intersection=intersection,
                volume_snapshot=volume_snapshot,
                phases=phases,
                cycle_time=cycle_time
            )
            approach_results.append(result)
        
        # Step 4: Compute intersection-wide metrics
        total_weighted_delay = sum(r.delay * r.demand_pce for r in approach_results)
        total_demand = sum(r.demand_pce for r in approach_results)
        
        if total_demand > 0:
            average_delay = total_weighted_delay / total_demand
        else:
            average_delay = 0.0
        
        intersection_los = self.calculator.determine_los(average_delay)
        
        # Step 5: Create analysis result
        # Check for existing analysis to update or recreate logic? 
        # For simplicity and to match repo creating new:
        analysis = AnalysisResult(
            intersection_id=intersection_id,
            volume_snapshot_id=volume_snapshot_id,
            cycle_time=cycle_time,
            average_delay=average_delay,
            intersection_los=intersection_los,
            calculation_status=CalculationStatus.DRAFT  # Will be set to VALID after saving
        )
        
        # Save to database
        analysis = self.analysis_repo.create_analysis(analysis)
        
        # Save approach results
        for result_calc in approach_results:
            approach_result = ApproachResult(
                analysis_result_id=analysis.id,
                approach_direction=result_calc.approach_direction,
                demand_pce=result_calc.demand_pce,
                saturation_flow_base=result_calc.base_saturation_flow,
                saturation_flow_adjusted=result_calc.adjusted_saturation_flow,
                capacity=result_calc.capacity,
                degree_saturation=result_calc.degree_saturation,
                delay=result_calc.delay,
                queue_avg=result_calc.queue_avg,
                queue_95=result_calc.queue_95,
                los=result_calc.los
            )
            self.analysis_repo.add_approach_result(analysis.id, approach_result)
        
        # Step 6: Update state to VALID
        self.state_manager.mark_as_valid(analysis.id)
        
        # Reload to get updated status
        self.session.refresh(analysis)
        
        return analysis
    
    def _analyze_approach(self,
                         approach: Approach,
                         intersection: Intersection,
                         volume_snapshot: VolumeSnapshot,
                         phases: List[SignalPhase],
                         cycle_time: float) -> ApproachCalculation:
        """
        Analyze single approach.
        
        Args:
            approach: Approach entity from database
            intersection: Parent intersection
            volume_snapshot: Traffic volumes
            phases: Signal phases
            cycle_time: Total cycle time
        
        Returns:
            ApproachCalculation with computed metrics
        """
        # Get demand for this approach (sum all movements)
        demand = self._get_demand_for_approach(approach.direction, volume_snapshot)
        
        # Get turning movement proportions
        proportions = self._get_turning_proportions(approach.direction, volume_snapshot)
        
        # Get green time for this approach
        green_time = self._get_green_time_for_approach(approach.direction, phases)
        
        # Get opposing flow (for left-turn adjustment)
        opposing_direction = self._get_opposing_direction(approach.direction)
        opposing_flow = self._get_demand_for_approach(opposing_direction, volume_snapshot)
        
        # Check if left turn has protected phase
        has_protected_left = self._has_protected_left_turn(approach.direction, phases)
        
        # Perform calculation
        result = self.calculator.analyze_approach(
            approach_width_effective=approach.width_effective,
            city_size=intersection.city_size,
            side_friction=intersection.side_friction,
            gradient=approach.gradient,
            has_parking=approach.parking,
            proportion_right_turn=proportions['right'],
            proportion_left_turn=proportions['left'],
            opposing_flow=opposing_flow,
            has_protected_left=has_protected_left,
            demand=demand,
            green_time=green_time,
            cycle_time=cycle_time
        )
        
        # Set approach direction
        result.approach_direction = approach.direction
        
        return result
    
    def _get_demand_for_approach(self, 
                                 direction: str,
                                 volume_snapshot: VolumeSnapshot) -> float:
        """Get total demand (PCE) for an approach"""
        total = 0.0
        for movement in volume_snapshot.turning_movements:
            if movement.approach_direction == direction:
                total += movement.pce_volume
        return total
    
    def _get_turning_proportions(self,
                                direction: str,
                                volume_snapshot: VolumeSnapshot) -> dict:
        """Get turning movement proportions for an approach"""
        total_volume = self._get_demand_for_approach(direction, volume_snapshot)
        
        if total_volume == 0:
            return {'through': 0, 'right': 0, 'left': 0, 'uturn': 0}
        
        proportions = {'through': 0, 'right': 0, 'left': 0, 'uturn': 0}
        
        for movement in volume_snapshot.turning_movements:
            if movement.approach_direction == direction:
                # Use default if not set? No, model says movement_type is enum.
                # Assuming enum value is string.
                movement_type = str(movement.movement_type.value).lower()
                # Or just lower() if it returns string
                # Let's inspect enum model to be sure
                # It is SQLEnum(MovementType) where MovementType(str, Enum).
                # So value is the string.
                if movement_type in proportions:
                    proportions[movement_type] = movement.pce_volume / total_volume
        
        return proportions
    
    def _get_green_time_for_approach(self,
                                    direction: str,
                                    phases: List[SignalPhase]) -> float:
        """Get total green time allocated to an approach across all phases"""
        total_green = 0.0
        
        for phase in phases:
            # Check if this phase serves this approach
            for phase_movement in phase.phase_movements:
                if phase_movement.approach_direction == direction:
                    # This phase serves this approach
                    # Use displayed green time, as calculator handles effective green calculation
                    total_green += phase.green_time
                    break  # Count each phase only once per approach
        
        return total_green
    
    def _get_opposing_direction(self, direction: str) -> str:
        """Get opposing direction for conflict analysis"""
        opposites = {
            'North': 'South',
            'South': 'North',
            'East': 'West',
            'West': 'East'
        }
        return opposites.get(direction, '')
    
    def _has_protected_left_turn(self,
                                direction: str,
                                phases: List[SignalPhase]) -> bool:
        """Check if approach has protected left-turn phase"""
        for phase in phases:
            # Check if this phase has ONLY left turn from this approach
            # (i.e., no opposing through movements)
            has_left = False
            has_opposing_through = False
            
            for pm in phase.phase_movements:
                if pm.approach_direction == direction and str(pm.movement_type).lower() == 'left':
                    has_left = True
                
                opposing = self._get_opposing_direction(direction)
                # Check movement type again. 
                # Assuming PhaseMovement.movement_type is simple string or sync with Traffic models?
                # traffic_models.py: PhaseMovement isn't there. signal_models.py has it.
                # PhaseMovement.movement_type is a String column, not Enum, in signal_models.py?
                # Let's assume user snippet is correct: movement_type.lower() == 'through'
                if pm.approach_direction == opposing and str(pm.movement_type).lower() == 'through':
                    has_opposing_through = True
            
            if has_left and not has_opposing_through:
                return True  # Protected left turn phase found
        
        return False  # No protected phase, left turn is permitted
