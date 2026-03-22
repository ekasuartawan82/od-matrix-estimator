import logging
import time
import numpy as np
from typing import Optional, Callable, Dict, Tuple, Any, List
import json

from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.forecasting.interface import ForecastingEngine
from od_matrix_app.forecasting.furness import FurnessForecasting
from od_matrix_app.forecasting.dcgr import DCGRForecasting
from od_matrix_app.forecasting.types import ForecastResult as ForecastResultDTO, EngineStats
from od_matrix_app.forecasting.exceptions import (
    InvalidScenarioError, MissingDataError, EngineExecutionError, PersistenceError
)
from od_matrix_app.database.models import ForecastScenario, ODMatrix, ForecastResult

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[str, float], None]

class ForecastingService:
    """
    Service for OD matrix forecasting workflows.
    
    Responsibilities:
    - Orchestrate forecast execution (Furness/DCGR)
    - Manage database transactions (Strict Read/Write separation)
    - Handle error recovery
    - Provide progress feedback
    
    Dependencies:
    - UnitOfWork: Database access
    - ForecastingEngine: Algorithm execution
    """
    
    def __init__(self, uow: UnitOfWork):
        self.uow = uow
        # Registry of available engines
        self.engines: Dict[str, ForecastingEngine] = {
            'furness': FurnessForecasting(),
            'dcgr': DCGRForecasting(epsilon_floor=0.01)
        }
    
    def run_forecast(
        self, 
        scenario_id: int, 
        progress_callback: Optional[ProgressCallback] = None
    ) -> Tuple[np.ndarray, ForecastResultDTO]:
        """
        Execute forecast for given scenario.
        
        Transaction Semantics:
        - READ Phase: Single transaction to load ALL data into memory.
        - EXECUTION Phase: No transaction. purely CPU bound.
        - WRITE Phase: Single atomic transaction to save results.
          
        Args:
            scenario_id: Database ID of scenario configuration
            progress_callback: Optional progress monitor (msg, pct)
            
        Returns:
            Tuple[np.ndarray, ForecastResultDTO]: (forecasted_matrix, metadata)
            
        Raises:
            InvalidScenarioError: Scenario configuration invalid
            MissingDataError: Required input data not found
            EngineExecutionError: Forecasting failed
            PersistenceError: Database write failed
        """
        start_time = time.time()
        
        # --- PHASE 1: READ (Database Access) ---
        if progress_callback:
            progress_callback("Loading and validating data...", 0.10)
            
        try:
            # Single session for reading all required data
            with self.uow:
                scenario = self.uow.forecast_scenarios.get_by_id(scenario_id)
                if not scenario:
                    raise InvalidScenarioError(scenario_id, ["Scenario ID not found"])
                
                # Capture primitive values to avoid DetachedInstanceError
                project_id = scenario.project_id
                method_name = scenario.forecast_method.lower()
                base_matrix_id = scenario.base_matrix_id
                
                # Fetch related data
                matrix_record = self.uow.od_matrices.get_by_id(base_matrix_id)
                if not matrix_record:
                    raise MissingDataError("ODMatrix", base_matrix_id)
                
                # Fetch Zones for robust mapping
                zones = self.uow.zones.get_by_project(project_id)
                if not zones:
                    raise InvalidScenarioError(scenario_id, [f"No zones found for project {project_id}"])
                
                # Fetch Growth Factors
                factors = self.uow.growth_factors.get_by_scenario(scenario_id)
                
                # Extract matrix data (handle potential JSON complications)
                raw_matrix_data = matrix_record.matrix_data
                
            # Session closed here. All data should be in local variables.
            
        except Exception as e:
            # Re-raise known errors, wrap unknown
            if isinstance(e, (InvalidScenarioError, MissingDataError)):
                raise
            logger.error(f"Failed during read phase: {e}", exc_info=True)
            raise InvalidScenarioError(scenario_id, [f"Read phase failed: {str(e)}"])

        # --- PHASE 2: PREPARATION (CPU) ---
        if method_name not in self.engines:
            raise InvalidScenarioError(scenario_id, [f"Unknown forecast method: {method_name}"])
            
        engine = self.engines[method_name]
        
        # Parse Matrix
        base_matrix = self._parse_matrix_data(raw_matrix_data, base_matrix_id)
        
        # Prepare Targets (Zone Mapping & Calculation)
        base_matrix, target_P, target_A = self._prepare_targets_with_mapping(
            base_matrix=base_matrix, 
            factors=factors, 
            zones=zones, 
            scenario_id=scenario_id
        )
        
        # --- PHASE 3: EXECUTION (CPU) ---
        if progress_callback:
            progress_callback(f"Running {method_name.upper()} algorithm...", 0.30)
            
        try:
            result_matrix, stats = engine.run(
                base_matrix=base_matrix,
                target_productions=target_P,
                target_attractions=target_A
            )
        except Exception as e:
            logger.error(f"Engine execution failed: {e}", exc_info=True)
            raise EngineExecutionError(method_name, str(e))
            
        if not stats.converged:
            logger.warning(f"Forecast {scenario_id} did not strictly converge.")
            
        # --- PHASE 4: PERSISTENCE (WRITE Transaction) ---
        if progress_callback:
            progress_callback("Saving results...", 0.90)
            
        try:
            # Pass scenario name for better matrix labeling
            return self._save_result_atomic(
                scenario_id, project_id, result_matrix, stats, start_time, 
                scenario_name=scenario.name 
            )
        except Exception as e:
            msg = f"Failed to persist results for scenario {scenario_id}"
            logger.critical(f"{msg}: {e}", exc_info=True)
            raise PersistenceError(msg, e)
        finally:
            if progress_callback:
                progress_callback("Completed", 1.0)

    def _parse_matrix_data(self, raw_data: Any, matrix_id: int) -> np.ndarray:
        """Safe extraction of matrix data with corruption recovery."""
        try:
            if raw_data is None:
                raise ValueError("Matrix data is None")
            
            # Robust JSON handling (safety net for DB inconsistencies)
            if isinstance(raw_data, str):
                logger.warning(
                    f"⚠️ Matrix {matrix_id} stored as STRING (legacy format). "
                    "This is deprecated. Consider running DB migration to JSON column type."
                )
                try:
                    raw_data = json.loads(raw_data)
                except json.JSONDecodeError:
                    raise ValueError(f"Matrix {matrix_id}: Stored as string but invalid JSON (corruption)")
            
            matrix = np.array(raw_data)
            
            # Validate Dimensions
            if matrix.ndim != 2:
                # Try simple recovery for 1D arrays if square
                if matrix.ndim == 1 and matrix.size > 0:
                     n = int(np.sqrt(matrix.size))
                     if n * n == matrix.size:
                         matrix = matrix.reshape((n, n))
                         logger.warning(f"Auto-reshaped 1D matrix {matrix_id} to {n}x{n}")
                     else:
                         raise ValueError(f"Found 1D matrix of size {matrix.size} (not square)")
                else:
                     raise ValueError(f"Found {matrix.ndim}D array, expected 2D square")
            
            rows, cols = matrix.shape
            if rows != cols:
                 raise ValueError(f"Matrix is not square ({rows}x{cols})")
                 
            return matrix
            
        except Exception as e:
             # Detailed user-facing error
             raise InvalidScenarioError(0, [
                 f"Base Matrix (ID {matrix_id}) has invalid structure.",
                 f"Issue: {str(e)}",
                 "This likely indicates database corruption or upstream data errors.",
                 "Action: Try re-running calibration to regenerate this matrix."
             ])

    def _prepare_targets_with_mapping(
        self, 
        base_matrix: np.ndarray, 
        factors: List[Any], 
        zones: List[Any],
        scenario_id: int
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Map growth factors to matrix indices using robust Zone ID mapping.
        """
        rows, cols = base_matrix.shape
        n_zones = rows
        
        if len(zones) != n_zones:
             raise InvalidScenarioError(scenario_id, [
                 f"Zone count mismatch detected!",
                 f"Base Matrix dimensions: {n_zones}x{n_zones}",
                 f"Project currently has: {len(zones)} zones",
                 "This indicates the base matrix was created for a different zone configuration.",
                 "Action: Either:",
                 "  1. Restore project to original zone configuration, OR",
                 "  2. Re-run calibration with current zones to generate compatible base matrix."
             ])
        
        # Create robust mapping: Zone ID (PK) -> Matrix Index
        # Assumption: Matrix rows/cols correspond to Sorted Zone IDs (Logical)
        sorted_zones = sorted(zones, key=lambda z: z.zone_id)
        # Use Primary Key for Factor lookup, but Index respects Logical Sort order
        zone_pk_to_idx = {z.id: i for i, z in enumerate(sorted_zones)}
        
        # Initialize Factors
        G_P = np.ones(n_zones, dtype=float)
        G_A = np.ones(n_zones, dtype=float)
        
        valid_factors_count = 0
        
        for f in factors:
            if f.zone_id not in zone_pk_to_idx:
                logger.warning(f"Growth factor for unknown Zone PK {f.zone_id} ignored.")
                continue
                
            idx = zone_pk_to_idx[f.zone_id]
            
            if idx >= n_zones:
                 # Should be caught by earlier mismatch warning, but safety check
                 continue
                 
            G_P[idx] = f.production_factor
            G_A[idx] = f.attraction_factor
            valid_factors_count += 1
            
        # Validate Coverage
        if valid_factors_count == 0:
            raise InvalidScenarioError(scenario_id, [
                "No valid growth factors found for any zone!",
                "Forecasting requires at least one zone-specific growth factor.",
                "Action: Define growth factors in the scenario configuration."
            ])

        if valid_factors_count < n_zones:
            missing_count = n_zones - valid_factors_count
            logger.warning(
                f"⚠️ Growth factors defined for {valid_factors_count}/{n_zones} zones. "
                f"{missing_count} zone(s) will use default factor 1.0 (no growth). "
                "This may be intentional for stable zones, but verify your scenario configuration."
            )
            
        # Compute Targets
        base_P = base_matrix.sum(axis=1)
        base_A = base_matrix.sum(axis=0)
        
        target_P = base_P * G_P
        target_A = base_A * G_A
        
        return base_matrix, target_P, target_A
        
    def _save_result_atomic(
        self, 
        scenario_id: int,
        project_id: int,
        result_matrix: np.ndarray, 
        stats: EngineStats, 
        start_time: float,
        scenario_name: str
    ) -> Tuple[np.ndarray, ForecastResultDTO]:
        """Atomic write transaction."""
        execution_time = time.time() - start_time
        
        with self.uow:
            # 1. Create OD Matrix Record
            # Descriptive Method Name: "Forecast: 2030 High Growth (Furness)"
            method_label = f"Forecast: {scenario_name} ({stats.__class__.__name__.replace('Stats','')})"
            
            new_matrix = ODMatrix(
                project_id=project_id,
                matrix_type='forecast',
                matrix_data=result_matrix.tolist(),
                method_used=method_label,
                total_trips=float(np.sum(result_matrix)),
                parent_matrix_id=self.uow.forecast_scenarios.get_by_id(scenario_id).base_matrix_id
            )
            new_matrix = self.uow.od_matrices.add(new_matrix)
            # Flush to get ID
            self.uow.flush()
            
            # 2. Check for existing result and delete if necessary (Overwrite mode)
            existing_result = self.uow.forecast_results.get_by_scenario(scenario_id)
            if existing_result:
                logger.info(f"Overwriting existing forecast result for Scenario {scenario_id}")
                self.uow.forecast_results.delete(existing_result)
                self.uow.flush() # Ensure deletion is processed
            
            # 3. Create Forecast Result Record
            status_str = 'converged' if stats.converged else 'max_iterations'
            
            result_record = ForecastResult(
                scenario_id=scenario_id,
                forecasted_matrix_id=new_matrix.id,
                convergence_status=status_str,
                convergence_iterations=stats.iterations,
                final_convergence_error=stats.final_error,
                computation_time_seconds=execution_time,
                max_row_error=stats.final_error,
                max_col_error=stats.final_error
            )
            self.uow.forecast_results.add(result_record)
            
            self.uow.commit() # Atomic Commit
            
            dto = ForecastResultDTO(
                scenario_id=scenario_id,
                result_matrix_id=new_matrix.id,
                stats=stats.__dict__,
                execution_time=execution_time,
                converged=stats.converged
            )
            
            return result_matrix, dto
