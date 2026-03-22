"""
Update Service
==============

Service orchestrating Maximum Entropy matrix updating.
"""

import logging
import numpy as np
import json
from typing import Dict, Optional, Tuple, List, Any
from dataclasses import asdict

from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.computational_engine.network_assignment import (
    TransportationNetwork,
    TrafficAssignment,
    Node,
    Link,
)
from od_matrix_app.computational_engine.validation_metrics import calculate_metrics
from od_matrix_app.services.update_result import UpdateResult, IterationMetrics
from od_matrix_app.database.models import ODMatrix, TrafficCount, NetworkLink, Zone, NetworkNode, Project
from sqlalchemy import text
import hashlib
from pathlib import Path

logger = logging.getLogger(__name__)


class ProgressCallback:
    """Callback interface for progress reporting."""

    def should_cancel(self) -> bool:
        """Check if operation should be cancelled."""
        raise NotImplementedError

    def on_progress(self, iteration: int, metrics: dict):
        """Report progress update."""
        raise NotImplementedError


class UpdateService:
    """Service for updating OD matrices using Maximum Entropy."""

    def run_update(
        self,
        project_id: int,
        prior_matrix_id: int,
        parameters: Dict[str, Any],
        progress_callback: Optional[ProgressCallback] = None,
        assignment_method: str = 'aon',
        peak_hour_factor: Optional[float] = None,
        use_msa: bool = False
    ) -> UpdateResult:
        """
        Run the ME optimization workflow.

        Args:
            project_id: Project ID
            prior_matrix_id: ID of matrix to update (prior)
            parameters: Optimization params (learning_rate, max_iter, tolerance)
            progress_callback: Optional callback for progress/cancellation

        Returns:
            UpdateResult object containing updated matrix and metadata
        """

        logger.info(
            f"Starting matrix update for project {project_id}, prior {prior_matrix_id}"
        )
        
        # 0. Context & Preflight
        try:
            self._log_db_context()
            self._run_preflight_checks(project_id)
        except Exception as e:
            logger.error(f"Preflight Failed: {e}")
            raise RuntimeError(f"Preflight Check Failed: {e}")

        with UnitOfWork() as uow:
            # 1. Load Data
            prior_matrix_obj = uow.od_matrices.get_by_id(prior_matrix_id)
            if not prior_matrix_obj:
                raise ValueError(f"Matrix {prior_matrix_id} not found")

            zones = uow.zones.get_by_project(project_id)
            if not zones:
                raise ValueError("No zones found for project")

            # Sort zones by ID to ensure index stability
            zones.sort(key=lambda z: z.zone_id)
            zone_map = {z.id: i for i, z in enumerate(zones)}
            n_zones = len(zones)

            # Use helper method to ensure correct deserialization
            prior_matrix = prior_matrix_obj.get_matrix_as_numpy()
            if prior_matrix.size == 0:
                raise ValueError("Prior matrix data is empty")

            if prior_matrix.shape != (n_zones, n_zones):
                # Try to resize or fail. For now, fail safe.
                raise ValueError(
                    f"Matrix shape {prior_matrix.shape} does not match zone count {n_zones}"
                )

            # Load Network and Counts
            network_nodes = uow.network_nodes.get_by_project(project_id)
            network_links = uow.network_links.get_by_project(project_id)

            # FIX A: Build authoritative lookup (Node PK -> Zone ID) from Zones table
            valid_centroid_map = {z.centroid_node_id: z.zone_id for z in zones if z.centroid_node_id}

            # Build network
            network = TransportationNetwork()
            for node in network_nodes:
                # Node(id, is_centroid, zone_id, x, y)
                # FIX A: Use authoritative map. Do not use node.zone_id_ref.
                real_zone_id = valid_centroid_map.get(node.id) if node.is_centroid else None
                
                engine_node = Node(
                    id=node.id,  # Use DB primary key for graph node ID
                    is_centroid=node.is_centroid,
                    zone_id=real_zone_id, 
                    x=node.x if node.x else 0.0,
                    y=node.y if node.y else 0.0,
                )
                network.add_node(engine_node)

            # Log Graph Evidence (User Requirement D)
            mapped_zones = sorted(network.centroid_map.keys())
            req_zones = sorted([z.zone_id for z in zones])
            logger.info(f"[GraphBuild] Configured Zones: {req_zones}")
            logger.info(f"[GraphBuild] Mapped Centroids: {mapped_zones}")
            if mapped_zones != req_zones:
                 logger.error(f"[GraphBuild] MISMATCH! Missing zones in centroid map: {set(req_zones) - set(mapped_zones)}")
            
            # (Loop for manual map set removed as we did it in constructor)

            for link in network_links:
                # Assuming cost = length/speed etc. same as AssignmentService
                cost = link.length
                if hasattr(link, "free_flow_speed") and link.free_flow_speed > 0:
                    cost = (link.length / link.free_flow_speed) * 60

                engine_link = Link(
                    id=link.id, 
                    u=link.source_node_id, 
                    v=link.target_node_id, 
                    cost=cost,
                    capacity=getattr(link, 'capacity', 99999.0) # Load Capacity for UE
                )
                network.add_link(engine_link)

            # Load traffic counts (DB ID -> Volume)
            # Use helper to handle averaging duplicates
            counts = self._load_traffic_counts(project_id)

            if not counts:
                # If no counts, we cannot update. Return prior matrix as result.
                logger.warning("No traffic counts found. Returning prior matrix unchanged.")
                
                # Mock metrics for prior (cannot calculate RMSE without counts)
                # But we can say RMSE is 0 relative to nothing? No.
                # If no counts, RMSE is undefined or 0? 
                # Let's assume metrics are 0.
                metrics_dict = {
                     'rmse': 0.0, 'r_squared': 0.0, 'geh_pass_rate': 0.0, 'geh_avg': 0.0
                }
                
                return UpdateResult(
                    project_id=project_id,
                    prior_matrix_id=prior_matrix_id,
                    prior_matrix_name=f"{prior_matrix_obj.matrix_type}",
                    updated_matrix=prior_matrix,
                    iteration_history=[],
                    prior_rmse=0.0, prior_r_squared=0.0, prior_geh_pass=0.0,
                    final_rmse=0.0, final_r_squared=0.0, final_geh_pass=0.0,
                    rmse_improvement_pct=0.0, r2_improvement_pct=0.0, geh_improvement_pts=0.0,
                    converged=True, final_iteration=0, 
                    convergence_reason="No traffic counts available - prior matrix returned unchanged",
                    parameters=parameters, success=True
                )

            # 2. Initial Assessment
            initial_metrics = self._calculate_metrics(
                prior_matrix, network, counts, zones
            )

            # 3. Run Optimization
            # 3. Run Optimization
            updated_matrix, history, converged, reason = self._run_me_optimization(
                prior_matrix, network, counts, parameters, zones, progress_callback,
                assignment_method=assignment_method, peak_hour_factor=peak_hour_factor,
                use_msa=use_msa
            )

            # 4. Final Assessment
            final_metrics = self._calculate_metrics(
                updated_matrix, network, counts, zones
            )

            # 5. Build Result
            # Calculate improvements first
            rmse_improvement_pct = (
                ((initial_metrics.rmse - final_metrics.rmse) / initial_metrics.rmse) * 100
                if initial_metrics.rmse != 0 else 0
            )
            
            # Determine success (converged AND improved)
            # Or just converged? The plan says "converged and improvement_pct > 0".
            # But sometimes improvement is 0 if already perfect.
            # Let's check: Convergence implies we found a minimum. 
            # If initial was perfect (RMSE=0), improvement is 0. Is that failure? No.
            # If initial RMSE > 0, we expect improvement.
            # Safe logic: Converged is primary. Improvement check is secondary sanity.
            # Plan requested: success=(converged and improvement_pct > 0)
            success = converged and (rmse_improvement_pct > 0 or initial_metrics.rmse < 1e-6)

            # 5. Build Result
            result = UpdateResult(
                project_id=project_id,
                prior_matrix_id=prior_matrix_id,
                prior_matrix_name=f"{prior_matrix_obj.matrix_type}",
                updated_matrix=updated_matrix,
                iteration_history=history,
                prior_rmse=initial_metrics.rmse,
                prior_r_squared=initial_metrics.r_squared,
                prior_geh_pass=initial_metrics.geh_pass_rate,
                final_rmse=final_metrics.rmse,
                final_r_squared=final_metrics.r_squared,
                final_geh_pass=final_metrics.geh_pass_rate,
                rmse_improvement_pct=rmse_improvement_pct,
                r2_improvement_pct=(
                    ((final_metrics.r_squared - initial_metrics.r_squared) / initial_metrics.r_squared) * 100
                    if initial_metrics.r_squared != 0 else 0
                ),
                geh_improvement_pts=final_metrics.geh_pass_rate - initial_metrics.geh_pass_rate,
                converged=converged,
                final_iteration=len(history),
                convergence_reason=reason,
                parameters=parameters,
                success=success
            )

            return result

    def _run_me_optimization(
        self,
        prior_matrix: np.ndarray,
        network: TransportationNetwork,
        counts: Dict[int, float],
        params: Dict[str, Any],
        zones: List,
        callback: Optional[ProgressCallback],
        assignment_method: str = 'aon',
        peak_hour_factor: Optional[float] = None,
        use_msa: bool = False
    ) -> Tuple[np.ndarray, List[IterationMetrics], bool, str]:
        """Run ME optimization loop."""

        current_matrix = prior_matrix.copy()
        iteration_history = []
        max_iter = params.get("max_iterations", 100)
        learning_rate = params.get("learning_rate", 0.1)
        tolerance = params.get("tolerance", 0.01)

        logger.info(f"MaxEnt Start: LR={learning_rate} (Type: {type(learning_rate)}), MaxIter={max_iter}, Tol={tolerance}")
        logger.info(f"Prior Matrix Sum: {prior_matrix.sum():.4f}")


        # Pre-calculation
        prior_target_O = prior_matrix.sum(axis=1)
        prior_target_D = prior_matrix.sum(axis=0)
        logger.info(f"Prior Targets: Sum(O)={prior_target_O.sum():.4f}, Sum(D)={prior_target_D.sum():.4f}")

        # Pre-calculate assignment paths if possible, but TrafficAssignment engine recalculates assignmnent
        # Ideally we would cache paths, but for Phase 3 we follow standard pattern.

        for iteration in range(1, max_iter + 1):
            # 1. Check cancellation
            if callback and callback.should_cancel():
                return current_matrix, iteration_history, False, "cancelled"

            # 2. Gradient Step
            # 2. Gradient Step
            gradient, non_zero_errors = self._compute_me_gradient(
                current_matrix, prior_matrix, network, counts, zones,
                assignment_method=assignment_method, peak_hour_factor=peak_hour_factor
            )
            grad_norm = np.linalg.norm(gradient)
            logger.debug(f"Iter {iteration}: Grad Norm={grad_norm:.6f}, NonZero Errors={non_zero_errors}")

            if iteration == 1 or iteration % 10 == 0:
                 logger.info(f"Iter {iteration}: Grad Norm={grad_norm:.6f}, Matrix Sum={current_matrix.sum():.4f}")


            # Update: MSA or Standard Gradient Descent
            step = learning_rate * gradient
            step = np.clip(step, -10.0, 10.0) # Always clip for safety
            
            if use_msa:
                # Method of Successive Averages
                # T_new = (1-a)*T_old + a*T_target
                # T_target = T_old - step (Proposed GD step)
                # alpha = 1 / k
                alpha = 1.0 / iteration # 1 at iter 1, 0.5 at iter 2...
                
                target_matrix = current_matrix - step
                new_matrix = (1.0 - alpha) * current_matrix + alpha * target_matrix
                # Simplify: new = current - alpha * step.
                # Effectively simpler decay. But explicit averaging logic.
            else:
                new_matrix = current_matrix - step
            
            # Delta Before Constraints (Raw)
            if iteration <= 1:
                delta_raw = np.max(np.abs(new_matrix - current_matrix))

            # 3. Enforce constraints
            # CRITICAL FIX: Pass Prior Marginals to prevent leakage
            current_matrix = self._enforce_constraints(new_matrix, prior_target_O, prior_target_D)
            
            # Delta After Constraints (Effective)
            if iteration <= 1:
                delta_constrained = np.max(np.abs(current_matrix - new_matrix)) # diff between raw and constrained?
                # User asked: delta_after_constraints = max(abs(T_balanced - T_current)) 
                # T_current here is new_matrix (from prev line). Wait.
                # "T_balanced" is return of enforce. "T_current" is matrix BEFORE enforce?
                # Let's interpret user intent: "Does the update survive constraints?"
                # So we compare constrained vs PREVIOUS loop step? Or vs raw-update?
                # "delta_after_constraints = max(abs(T_balanced - T_current))" 
                # implied T_current is the state at start of loop.
                # Let's log exactly what happens.
                # T_prev = start of loop
                # T_raw = T_prev - grad
                # T_final = enforce(T_raw)
                
                # Check 1: Did we move from prev? (T_raw - T_prev)
                # Check 2: Did constraint wipe it? (T_final - T_raw) OR (T_final - T_prev)
                
                # User metric: max(abs(T_raw - T_current)) where T_current likely means current_matrix from START of loop.
                # Correct.
                
                logger.info(f"Iter {iteration} Sanity: Delta Raw={delta_raw:.6f}")
                # And usually we want to know if T_final is still different from T_prev
                real_change = np.max(np.abs(current_matrix - (new_matrix + (learning_rate * gradient)))) # T_final - T_prev? No.
                # Let's just log max(abs(current_matrix - new_matrix)) to see how much constraints moved it.
                constraint_shift = np.max(np.abs(current_matrix - new_matrix))
                logger.info(f"Iter {iteration} Sanity: Constraint Shift={constraint_shift:.6f}")

            # 4. Metrics & Convergence (every N iterations)
            if iteration % 10 == 0 or iteration == 1:
                metrics = self._calculate_metrics(
                    current_matrix, network, counts, zones
                )

                iter_metric = IterationMetrics(
                    iteration=iteration,
                    rmse=metrics.rmse,
                    r_squared=metrics.r_squared,
                    geh_pass_percentage=metrics.geh_pass_rate,
                    average_geh=metrics.geh_avg,
                    learning_rate=learning_rate,
                )
                iteration_history.append(iter_metric)

                if callback:
                    callback.on_progress(iteration, metrics)

                # Check Convergence
                if len(iteration_history) >= 2:
                    prev_rmse = iteration_history[-2].rmse
                    curr_rmse = iter_metric.rmse
                    improvement = prev_rmse - curr_rmse

                    if 0 <= improvement < tolerance:  # Improvement small but positive
                        return current_matrix, iteration_history, True, "converged"

        return current_matrix, iteration_history, False, "max_iterations"

    def _compute_me_gradient(
        self,
        T_current: np.ndarray,
        T_prior: np.ndarray,
        network: TransportationNetwork,
        counts: Dict[int, float],
        zones: List,
        assignment_method: str = 'aon',
        peak_hour_factor: Optional[float] = None
    ) -> Tuple[np.ndarray, int]:
        """Compute ME gradient."""
        n_zones = T_current.shape[0]
        gradient = np.zeros_like(T_current)

        # 1. Entropy Term: ln(T/T0) + 1
        # Avoid div by zero or log(0)
        with np.errstate(divide="ignore", invalid="ignore"):
            # Add small epsilon to avoid 0 division if needed, or mask
            # T_prior should theoretically have structure. If T_prior is 0, we can't update that cell via ME generally
            # unless we handle sparse structure. Assuming structured prior.

            # If T_prior is 0, ratio is inf.
            valid_mask = (T_prior > 1e-9) & (T_current > 1e-9)

            term1 = np.zeros_like(T_current)
            term1[valid_mask] = np.log(T_current[valid_mask] / T_prior[valid_mask]) + 1

        gradient += term1

        # 2. Constraint Term: Sum(2 * (V_model - V_obs) * p_ij^k)
        # We need assignment volumes
        # 2. Assignment
        if assignment_method == 'ue':
            from od_matrix_app.computational_engine.user_equilibrium import UserEquilibriumAssignment
            # For Gradient Calculation, do we use Peak Hour Factor?
            # Yes, if provided, we must run assignment on Scaled Demand to get valid V_model.
            # But the Gradient needs to relate to the FULL demand matrix T_current.
            # If we scale T_current down, we get V_model_peak.
            # We compare V_model_peak to V_obs_peak?
            # Assume V_obs (counts) are Peak Hour counts if we are doing Peak Hour modeling?
            # Or V_obs are Daily counts?
            # If Matrix is Daily, and Counts are Daily.
            # But UE requires Peak Hour scaling to behave correctly.
            # This implies we must Scale T -> T_peak, Run UE -> V_peak.
            # BUT Counts are V_daily?
            # If so, we must Scale V_peak -> V_daily (multiply by 10) to compare with V_obs?
            # Logic:
            # 1. T_peak = T_current * factor
            # 2. V_peak = UE(T_peak)
            # 3. V_daily = V_peak / factor  (Upscale back to daily?)
            # Wait. If Counts are Hourly (MaxEnt usually uses hourly counts to update hourly matrix).
            # If Matrix is Daily. Counts are Daily.
            # Capacity is Hourly.
            # We used Factoring (in validation) to say "Daily Demand behaves like 10hr of Peak".
            # If we assume V_daily = 10 * V_peak.
            # Then V_model_daily = (UE(T_daily * 0.1) * 10).
            # This seems correct approximation.
            
            # Prepare Demand
            demand_matrix = T_current
            scale_result = 1.0
            
            if peak_hour_factor:
                 demand_matrix = T_current * peak_hour_factor
                 scale_result = 1.0 / peak_hour_factor # To convert V_peak back to V_daily scale for error calc
            
            ue_engine = UserEquilibriumAssignment(network)
            zone_ids = [z.zone_id for z in zones]
            res = ue_engine.run(demand_matrix, zone_ids, max_iterations=50, gap_tolerance=0.01, verbose=False)
            
            # Extract volumes and upscale if needed
            link_volumes = {}
            for k, v in res.link_volumes.items():
                link_volumes[k] = v * scale_result
                
        else:
            # AoN (Default) - No scaling supported/needed as it is linear? 
            # Actually, standard AoN ignores Capacity, so Scaling doesn't affect routing, only magnitude.
            # So T_daily -> V_daily directly.
            assignment_engine = TrafficAssignment(network)
            zone_ids = [z.zone_id for z in zones]
            res = assignment_engine.run(T_current, zone_ids)
            link_volumes = res.link_volumes

        # Calculate link errors
        link_errors = {}  # (V_model - V_obs)
        non_zero_errors = 0
        for lid, obs_vol in counts.items():
            model_vol = link_volumes.get(lid, 0.0)
            err = model_vol - obs_vol
            link_errors[lid] = err
            if abs(err) > 1e-6:
                non_zero_errors += 1

        # Backpropagate to OD
        # We need paths. assign_all_or_nothing internally computes paths but doesn't return them easily
        # without modifying engine.
        # For correctness in this Service, we re-compute shortest path to map Link -> OD
        # Optimization: Move path computation out of loop if static costs (Free flow)

        # Iterating all OD pairs is O(N^2 * PathLen).
        # Better: Iterate all Links with counts, add error to all OD pairs using that link.
        # But we only have OD -> Path mapping.

        # Simpler approach: Iterate OD, find path, sum errors.
        for i in range(n_zones):
            for j in range(n_zones):
                if i == j:
                    continue

                # Get path nodes
                origin_node = network.centroid_map.get(zone_ids[i])
                dest_node = network.centroid_map.get(zone_ids[j])

                if origin_node is None or dest_node is None:
                    continue

                path_links = network.get_shortest_path(origin_node, dest_node)

                sum_errors = 0.0
                for lid in path_links:
                    if lid in link_errors:
                        sum_errors += link_errors[lid]

                # Add to gradient: 2 * sum_errors
                # We use a lambda multiplier, implicitly 1 here or absorbed in learning rate
                # Add to gradient: 2 * sum_errors
                # We use a lambda multiplier, implicitly 1 here or absorbed in learning rate
                gradient[i, j] += 2 * sum_errors

        return gradient, non_zero_errors

    def _load_traffic_counts(self, project_id: int) -> Dict[int, float]:
        """
        Load traffic counts for project.
        Returns: Dict[link_id, volume]
        """
        counts = {}
        with UnitOfWork() as uow:
            # FIX B: Filter counts to road-only
            # Join TrafficCount -> NetworkLink and check link_type='road'
            results = (
                uow.session.query(TrafficCount, NetworkLink)
                .join(NetworkLink, TrafficCount.link_id == NetworkLink.id)
                .filter(TrafficCount.project_id == project_id)
                .filter(NetworkLink.link_type == 'road')
                .all()
            )
            
            # Results is list of tuples (TrafficCount, NetworkLink)
            for tc, link in results:
                # Average counts if multiple exist for same link
                if tc.link_id in counts:
                    counts[tc.link_id] = (counts[tc.link_id] + tc.volume) / 2.0
                else:
                    counts[tc.link_id] = float(tc.volume)
            
            logger.info(f"[CountLoad] Loaded {len(counts)} valid road counts.")

        return counts

    def _enforce_constraints(self, matrix: np.ndarray, target_O: np.ndarray = None, target_D: np.ndarray = None) -> np.ndarray:
        """
        Enforce non-negativity and balancing constraints.

        1. Non-negativity (T >= 0)
        2. Row sums = productions (via Furness using target_O)
        3. Column sums = attractions (via Furness using target_D)
        
        If target_O/D are None, they default to current matrix sums (Legacy/Drifting behavior).
        For proper MaxEnt, they should be the Prior's marginals.
        """
        # 1. Non-negativity
        matrix = np.maximum(matrix, 0.0)

        # 2. Re-balance with quick Furness (10 iterations sufficient)
        # Using explicit targets to prevent leakage ('locking in' gradient reductions)
        matrix = self._quick_furness(matrix, target_O, target_D, max_iter=10)

        return matrix

    def _quick_furness(self, T: np.ndarray, target_O: np.ndarray = None, target_D: np.ndarray = None, max_iter: int = 10) -> np.ndarray:
        """
        Quick Furness balancing to restore O-D constraints.
        If targets are NOT provided, it balances to current row/col sums (drift).
        """
        # Initialize targets if not provided (Legacy behavior)
        if target_O is None:
            target_O = T.sum(axis=1)
        if target_D is None:
            target_D = T.sum(axis=0)

        # Ensure total O = total D for convergence (normalize D to match O)
        total_O = target_O.sum()
        total_D = target_D.sum()
        
        # Avoid division by zero if empty matrix
        if total_D > 1e-9:
            target_D = target_D * (total_O / total_D)

        for _ in range(max_iter):
            # Row balance
            row_sums = T.sum(axis=1)
            row_factors = np.divide(
                target_O, row_sums, out=np.ones_like(target_O), where=row_sums > 1e-9
            )
            T = T * row_factors[:, np.newaxis]

            # Column balance
            col_sums = T.sum(axis=0)
            col_factors = np.divide(
                target_D, col_sums, out=np.ones_like(target_D), where=col_sums > 1e-9
            )
            T = T * col_factors[np.newaxis, :]

        return T

    def _calculate_metrics(self, matrix, network, counts, zones) -> Dict[str, float]:
        """Helper to calc metrics."""
        engine = TrafficAssignment(network)
        zone_ids = [z.zone_id for z in zones]
        res = engine.run(
            matrix, zone_ids
        )  # Using full assignment (AoN or capacity constrained)

        # Extract comparison
        obs_vec = []
        model_vec = []

        for lid, obs in counts.items():
            model = res.link_volumes.get(lid, 0.0)
            obs_vec.append(obs)
            model_vec.append(model)

        return calculate_metrics(np.array(model_vec), np.array(obs_vec))

    def save_updated_matrix(
        self, project_id: int, result: UpdateResult, name: str
    ) -> int:
        """Save result to DB."""
        with UnitOfWork() as uow:
            new_matrix = ODMatrix(
                project_id=project_id,
                # name column does not exist
                matrix_data=json.dumps(
                    result.updated_matrix.tolist()
                ),  # Ensure JSON string
                matrix_type="calibrated",
                method_used="max_entropy",
                parameters=json.dumps(
                    {
                        "prior_matrix_id": result.prior_matrix_id,
                        "rmse_improvement": f"{result.rmse_improvement_pct:.1f}%",
                        "description": f"Updated from {result.prior_matrix_name}",
                    }
                ),
            )
            uow.od_matrices.add(new_matrix)
            uow.commit()  # Get ID
            return new_matrix.id

    def _log_db_context(self):
        """Log absolute DB path and SHA256 context."""
        with UnitOfWork() as uow:
            # Try to get path from engine
            db_url = str(uow.session.bind.url)
            logger.info(f"[CRITICAL_CONTEXT] DB URL: {db_url}")
            
            if "sqlite" in db_url:
                 path_str = db_url.replace("sqlite:///", "")
                 p = Path(path_str)
                 if p.exists():
                     with open(p, "rb") as f:
                        digest = hashlib.sha256(f.read()).hexdigest()
                     logger.info(f"[CRITICAL_CONTEXT] DB Path: {p.absolute()} | SHA256: {digest}")
                 else:
                     logger.error(f"[CRITICAL_CONTEXT] DB File not found at {p}")

    def _run_preflight_checks(self, project_id: int):
        """Fail-fast checks for data integrity."""
        with UnitOfWork() as uow:
            # 1. Zones
            z_count = uow.session.query(Zone).filter_by(project_id=project_id).count()
            
            # 2. Centroids
            # Join required? No, just check nodes marked as centroid for this project
            c_count = uow.session.query(NetworkNode).filter_by(project_id=project_id, is_centroid=True).count()
            
            # 3. Roads
            r_count = uow.session.query(NetworkLink).filter_by(project_id=project_id, link_type='road').count()

            # 4. Connectors
            conn_count = uow.session.query(NetworkLink).filter_by(project_id=project_id, link_type='connector').count()
            
            # 5. Traffic Counts
            tc_count = uow.session.query(TrafficCount).filter_by(project_id=project_id).count()
            
            # 6. Matched Counts (TrafficCount.link_id IN (SELECT id FROM network_links WHERE type='road'))
            # Native SQL for speed/clarity
            sql = text("""
                SELECT COUNT(*) 
                FROM traffic_counts tc
                JOIN network_links nl ON tc.link_id = nl.id
                WHERE tc.project_id = :pid AND nl.link_type = 'road'
            """)
            matched_count = uow.session.execute(sql, {"pid": project_id}).scalar()
            
            logger.info(f"[PREFLIGHT] Project {project_id}: Zones={z_count}, Centroids={c_count}, Roads={r_count}, Connectors={conn_count}")
            logger.info(f"[PREFLIGHT] Counts={tc_count}, Matched (Roads)={matched_count}")
            
            errors = []
            if z_count < 2:
                errors.append(f"Insufficient zones: {z_count} (Require >= 2)")
            if r_count == 0:
                errors.append("No road links found")
            if matched_count == 0:
                errors.append("No traffic counts matched to ROAD links")
                
            if errors:
                raise ValueError("Guardrail Violations: " + "; ".join(errors))
