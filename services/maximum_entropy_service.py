"""
Maximum Entropy OD Matrix Updating Service
===========================================

Implements Maximum Entropy method for updating OD matrices using traffic counts.

Mathematical Foundation:
-----------------------
Minimize: L(T) = Σᵢⱼ Tᵢⱼ ln(Tᵢⱼ/T⁰ᵢⱼ)  [Information gain - stay close to prior]

Subject to:
- Σⱼ Tᵢⱼ = Oᵢ  [Production constraints]
- Σᵢ Tᵢⱼ = Dⱼ  [Attraction constraints]
- Σᵢⱼ Tᵢⱼ · aᵢⱼᵏ ≈ Vₖ  [Traffic count matching]

Solution: Gradient descent with Furness re-balancing

Day 26-27 Learning Objectives:
- Understand sparse matrix operations for efficiency
- Implement iterative optimization with convergence detection
- Handle numerical stability in gradient calculations
- Design progress monitoring for long-running operations
"""

from typing import Dict, List, Optional, Tuple, Callable
import numpy as np
from scipy.sparse import lil_matrix, csr_matrix
import logging
from dataclasses import dataclass
import time

logger = logging.getLogger(__name__)


@dataclass
class IterationStats:
    """Statistics for a single optimization iteration."""
    iteration: int
    objective: float
    rmse: float
    r_squared: float
    geh_pass_rate: float
    gradient_norm: float
    step_size: float
    computation_time: float


@dataclass
class OptimizationResult:
    """Complete results from ME optimization."""
    updated_matrix: np.ndarray
    converged: bool
    final_iteration: int
    final_objective: float
    iteration_history: List[IterationStats]
    improvement_metrics: Dict
    convergence_reason: str = "Unknown"
    

class MaximumEntropyService:
    """
    Service for Maximum Entropy OD matrix updating.
    
    This is the CORE of professional OD estimation software.
    Takes "good" gravity model (87% GEH) → "excellent" updated matrix (95%+ GEH)
    
    Architecture:
    1. Precompute assignment matrix (expensive, do once)
    2. Iterative optimization loop:
       - Assign current matrix
       - Calculate link errors
       - Compute gradient
       - Update matrix
       - Re-balance constraints
       - Check convergence
    3. Return optimized matrix + diagnostic info
    """
    
    def __init__(self):
        self.assignment_matrix = None  # Sparse matrix (n_links × n_zones²)
        self.network = None
        self.zone_ids = None
        
    # ========================================================================
    # PHASE 1: ASSIGNMENT MATRIX CONSTRUCTION
    # ========================================================================
        
    def build_assignment_matrix(
        self, 
        network: 'TransportationNetwork', 
        zone_ids: List[int]
    ) -> csr_matrix:
        """
        Precompute which OD pairs use which links.
        
        This is the most expensive step - computing shortest paths for ALL zone pairs.
        But we do it ONCE and reuse for all iterations.
        
        Matrix Structure:
        -----------------
        A[k, (i,j)] = 1 if shortest path from zone i→j uses link k
                    = 0 otherwise
        
        Shape: (n_links, n_zones × n_zones)
        
        Example for 7 zones:
        - 49 OD pairs (including intrazonal)
        - 42 interzonal pairs (diagonal excluded)
        - If network has 50 links → A is (50 × 49) matrix
        - But SPARSE! Most entries are zero
        
        Why Sparse?
        -----------
        Zone 1→7 path might use 4 links out of 50 total.
        So that column has 4 ones, 46 zeros → 92% sparse!
        
        Sparse storage: Only store non-zero entries
        Dense 50×49 = 2,450 floats × 8 bytes = 19.6 KB
        Sparse with 200 paths × 4 links = 800 entries = 6.4 KB (67% savings)
        
        For larger networks (20 zones, 200 links):
        Dense: 200 × 400 = 80,000 × 8 bytes = 640 KB
        Sparse: ~2,000 entries = 16 KB (97% savings!)
        
        Returns:
            CSR sparse matrix for efficient matrix-vector multiplication
        """
        logger.info("Building assignment matrix (this may take 1-2 minutes)...")
        
        n_zones = len(zone_ids)
        n_links = len(network.links)
        
        logger.info(f"  Zones: {n_zones}, Links: {n_links}")
        logger.info(f"  Matrix size: {n_links} × {n_zones * n_zones} = {n_links * n_zones * n_zones:,} cells")
        
        # 1. Initialize sparse matrix
        # (n_links × n_{zones}^2)
        n_pairs = n_zones * n_zones
        A = lil_matrix((n_links, n_pairs), dtype=np.int8)
        
        # 2. Map IDs 
        # (Assuming zone_ids are 0-indexed or we use logical indexing if they match perfectly, 
        #  but strict mapping is safer)
        # However, for simplicity and performance in the loop, let's assume zone_ids list index 
        # corresponds to matrix row/col index.
        # So we just map zone_id -> network_node_id happens inside get_shortest_path via centroid map.
        # But we DO need to map link_id -> row index for the matrix A.
        
        link_ids = sorted(list(network.links.keys()))
        link_to_row = {lid: i for i, lid in enumerate(link_ids)}
        
        # 3. Build Matrix
        count = 0
        total_pairs = n_pairs
        
        for i, origin_zone in enumerate(zone_ids):
            for j, dest_zone in enumerate(zone_ids):
                # Flattened index for OD pair (i, j)
                pair_idx = i * n_zones + j
                
                if i == j:
                    continue # Intrazonal: usually 0 links, or ignore.
                
                # Find path
                path_links = self._find_path_links(network, origin_zone, dest_zone)
                
                for lid in path_links:
                    if lid in link_to_row:
                        row_idx = link_to_row[lid]
                        A[row_idx, pair_idx] = 1
                
                count += 1
                if count % 100 == 0:
                     pass # avoiding excessive logging
                     
        # 4. Convert to CSR
        A_csr = A.tocsr()
        sparsity = A_csr.nnz / (n_links * n_pairs) if n_pairs > 0 else 0
        logger.info(f"  Assignment Matrix Built. Sparsity: {sparsity * 100:.2f}% non-zero")
        
        return A_csr
        
    def _find_path_links(
        self, 
        network: 'TransportationNetwork',
        origin_zone: int,
        dest_zone: int
    ) -> List[int]:
        """
        Find link IDs in shortest path from origin to destination.
        
        Helper method for building assignment matrix.
        
        Implementation depends on your network_assignment.py structure.
        Options:
        1. Use network.find_shortest_path(origin, dest) if available
        2. Use TrafficAssignment internals
        3. Implement Dijkstra's algorithm
        
        Returns:
            List of link IDs in path order [5, 12, 18, 23]
        """
        if self.network is None and network is not None:
             # Just in case caller calls this directly without setting self.network, although unexpected in current flow.
             pass 

        # Map zone -> centroid node
        o_node = network.centroid_map.get(origin_zone)
        d_node = network.centroid_map.get(dest_zone)
        
        if o_node is None or d_node is None:
            return []
            
        return network.get_shortest_path(o_node, d_node)
        
    # ========================================================================
    # PHASE 2: GRADIENT COMPUTATION
    # ========================================================================
    
    def compute_gradient(
        self,
        T_current: np.ndarray,
        T_prior: np.ndarray,
        link_errors: np.ndarray,
        assignment_matrix: csr_matrix,
        entropy_weight: float = 1.0,
        counts_weight: float = 1.0
    ) -> np.ndarray:
        """
        Compute gradient ∇L of objective function.
        
        Objective Function:
        ------------------
        L(T) = α·L_entropy(T) + β·L_counts(T)
        
        Where:
        L_entropy = Σᵢⱼ Tᵢⱼ ln(Tᵢⱼ/T⁰ᵢⱼ)  [Stay close to prior]
        L_counts = Σₖ (Vₖ - V⁰ₖ)²  [Match traffic counts]
        
        Gradient Components:
        -------------------
        ∇L_entropy = ln(T/T_prior) + 1
        ∇L_counts = Aᵀ · (V_model - V_obs)
        
        Why this form?
        --------------
        Entropy gradient: Derivative of x ln(x/y) = ln(x/y) + 1
        Counts gradient: Chain rule through assignment matrix
        
        Args:
            T_current: Current OD matrix (n_zones × n_zones)
            T_prior: Prior OD matrix from gravity model
            link_errors: (V_model - V_obs) for each link (n_links,)
            assignment_matrix: Sparse A from build_assignment_matrix()
            entropy_weight: α weight (default 1.0)
            counts_weight: β weight (default 1.0)
            
        Returns:
            Gradient matrix (n_zones × n_zones)
        """
        n_zones = T_current.shape[0]
        
        n_zones = T_current.shape[0]
        
        # Ensure float type for calculations
        T_curr_f = T_current.astype(float)
        T_prior_f = T_prior.astype(float)
        
        # 1. Entropy Gradient: ln(T_current/T_prior) + 1
        with np.errstate(divide='ignore', invalid='ignore'):
            # Ratio calculation safely
            ratio = np.divide(T_curr_f, T_prior_f, out=np.zeros_like(T_curr_f), where=T_prior_f!=0)
            
            # Log(ratio) safely
            log_ratio = np.log(ratio, out=np.zeros_like(T_curr_f), where=ratio>0)
            
            grad_entropy = log_ratio + 1
            
            # Explicitly zero out gradient where T_prior is 0 (structural zeros)
            grad_entropy[T_prior_f == 0] = 0.0
            
            # Handle edge case where T_current or T_prior is 0
            # If T_current is 0, log(0) is -inf, but we should treat gradient as appropriate for minimization.
            # Actually if T_current -> 0, x log x -> 0, but derivative ln(x) -> -inf.
            # However, standard practice to avoid numerical instability is clipping or setting to 0 if irrelevant.
            # If T_prior is 0, we can't update that cell (constraint), so gradient should be ignored or 0.
            
            grad_entropy[~np.isfinite(grad_entropy)] = 0.0
        
        # 2. Counts Gradient: A.T @ (V_model - V_obs)
        # link_errors = V_model - V_obs
        # A is (n_links, n_pairs)
        # grad_counts_flat is (n_pairs,)
        
        grad_counts_flat = assignment_matrix.T.dot(link_errors)
        grad_counts = grad_counts_flat.reshape(n_zones, n_zones, order='C') 
        # Note: 'C' order matches flattening 'pair_idx = i * n_zones + j' iff flattened row-major.
        
        # 3. Combine
        gradient = (entropy_weight * grad_entropy) + (counts_weight * grad_counts)
        return gradient
        
    # ========================================================================
    # PHASE 3: MATRIX UPDATE
    # ========================================================================
    
    def update_step(
        self,
        T_current: np.ndarray,
        gradient: np.ndarray,
        learning_rate: float,
        O: np.ndarray,
        D: np.ndarray
    ) -> np.ndarray:
        """
        Perform one gradient descent update with constraint enforcement.
        
        Gradient Descent Update:
        -----------------------
        T_new = T_current - α · ∇L
        
        Where α = learning_rate
        
        Constraint Enforcement:
        ----------------------
        After gradient step, matrix may violate:
        1. Non-negativity: Some T[i,j] < 0 (impossible!)
        2. Row sums: Σⱼ T[i,j] ≠ Oᵢ
        3. Column sums: Σᵢ T[i,j] ≠ Dⱼ
        
        Fix with:
        1. Clip negative values → 0
        2. Furness balancing to restore O-D sums
        
        Args:
            T_current: Current OD matrix
            gradient: Gradient from compute_gradient()
            learning_rate: Step size α (0.05 - 0.2 typical)
            O: Production vector (row sum targets)
            D: Attraction vector (column sum targets)
            
        Returns:
            Updated and balanced OD matrix
        """
        # 1. Gradient Descent Step
        T_new = T_current - (learning_rate * gradient)
        
        # 2. Enforce Non-negativity
        # Clip to 0 (cannot have negative trips)
        T_new = np.maximum(T_new, 0.0)
        
        # 3. Furness Re-Balancing
        # Need to import furness_balance
        from od_matrix_app.computational_engine.furness_balancing import furness_balance
        
        result = furness_balance(
            T_new,
            target_origins=O,
            target_destinations=D,
            tolerance=0.01,
            max_iter=20
        )
        
        return result.balanced_matrix
        
    # ========================================================================
    # PHASE 4: OBJECTIVE FUNCTION
    # ========================================================================
    
    def calculate_total_objective(
        self,
        T_current: np.ndarray,
        T_prior: np.ndarray,
        link_flows: np.ndarray,
        observed_flows: np.ndarray,
        entropy_weight: float = 1.0,
        counts_weight: float = 1.0
    ) -> Tuple[float, float, float]:
        """
        Calculate COMPOSITE objective: Entropy (Divergence) + Count Error.
        
        Minimize: J(T) = α·Σ T ln(T/T⁰) + β·MSE(Counts)
        
        Args:
            T_current: Current matrix
            T_prior: Prior matrix
            link_flows: Vector of modeled flows on count links
            observed_flows: Vector of observed flows
            entropy_weight: α
            counts_weight: β
            
        Returns:
            (total_objective, entropy_term, mse_term)
        """
        # 1. Entropy Term (Kullback-Leibler Divergence approx)
        # Σ T ln(T/T⁰)
        T_curr_f = T_current.astype(float)
        T_prior_f = T_prior.astype(float)
        
        with np.errstate(divide='ignore', invalid='ignore'):
            # Only compute where T_current > 0 to avoid log(0)
            # And T_prior > 0 to avoid division by zero
            mask = (T_curr_f > 0) & (T_prior_f > 0)
            
            term = np.zeros_like(T_curr_f)
            term[mask] = T_curr_f[mask] * np.log(T_curr_f[mask] / T_prior_f[mask])
            
            # If T_curr=0, limit is 0. If T_prior=0, deviation is infinite (banned).
            # Assuming structural zeros match.
            entropy_term = np.sum(term)
            
        # 2. Counts Term (MSE)
        # Σ (V_mod - V_obs)² / N
        # Standardize by count magnitude? Usually just MSE or SSE.
        # User suggested MSE.
        diff = link_flows - observed_flows
        mse_term = np.mean(diff ** 2) if len(diff) > 0 else 0.0
        
        # 3. Total
        total_obj = (entropy_weight * entropy_term) + (counts_weight * mse_term)
        
        return total_obj, entropy_term, mse_term

    def calculate_objective(self, T_current, T_prior):
         # DEPRECATED: Use calculate_total_objective
         # Kept for compatibility if needed, but we switch to total.
         obj, _, _ = self.calculate_total_objective(T_current, T_prior, np.array([]), np.array([]))
         return obj
        
    # ========================================================================
    # PHASE 5: MAIN OPTIMIZATION LOOP
    # ========================================================================
    
    def run_maximum_entropy(
        self,
        project_id: int,
        prior_matrix_id: int,
        learning_rate: float = 0.1,
        max_iterations: int = 500,
        convergence_threshold: float = 0.01,
        gradient_threshold: float = 0.1, # New criterion
        weights: Optional[Dict[str, float]] = None,
        progress_callback: Optional[Callable] = None
    ) -> OptimizationResult:
        """
        Run complete Maximum Entropy optimization.
        
        This is the MAIN method that coordinates everything.
        
        Algorithm Overview:
        ------------------
        1. Load data (prior matrix, network, traffic counts)
        2. Build assignment matrix (expensive, done once)
        3. Initialize T = T_prior
        4. For each iteration:
           a. Assign T to network → get link volumes
           b. Compare with traffic counts → get errors
           c. Compute gradient ∇L
           d. Update: T ← T - α·∇L
           e. Re-balance: T ← Furness(T, O, D)
           f. Calculate objective L(T)
           g. Check convergence
           h. Report progress to UI
        5. Return optimized T + diagnostics
        
        Args:
            project_id: Database project ID
            prior_matrix_id: ID of prior OD matrix (from Day 24 calibration)
            learning_rate: Step size α (0.05-0.2 recommended)
            max_iterations: Maximum iterations (500-2000 typical)
            convergence_threshold: Stop if improvement < this (0.01 = 1%)
            progress_callback: Function(IterationStats) for UI updates
            
        Returns:
            OptimizationResult with final matrix and full history
        """
        logger.info("="*70)
        logger.info("MAXIMUM ENTROPY OPTIMIZATION")
        logger.info("="*70)
        logger.info(f"Project ID: {project_id}")
        logger.info(f"Prior Matrix ID: {prior_matrix_id}")
        logger.info(f"Learning Rate: {learning_rate}")
        logger.info(f"Max Iterations: {max_iterations}")
        weights = weights or {"entropy": 1.0, "counts": 1.0}
        
        logger.info(f"Learning Rate: {learning_rate}")
        logger.info(f"Max Iterations: {max_iterations}")
        logger.info(f"Convergence Threshold: {convergence_threshold * 100}%")
        logger.info(f"Weights: {weights}")
        logger.info("="*70)
        
        from od_matrix_app.repositories.unit_of_work import UnitOfWork
        from od_matrix_app.services.assignment_service import AssignmentService
        from od_matrix_app.computational_engine.network_assignment import TrafficAssignment
        from od_matrix_app.computational_engine.validation_metrics import calculate_metrics

        # 1. Load Prior Matrix
        with UnitOfWork() as uow:
            od_matrix_obj = uow.od_matrices.get_by_id(prior_matrix_id)
            if not od_matrix_obj:
                raise ValueError(f"Prior matrix {prior_matrix_id} not found")
            T_prior = od_matrix_obj.get_matrix_as_numpy()
            
            zones = uow.zones.get_by_project(project_id)
            zones = sorted(zones, key=lambda z: z.zone_id)
            zone_ids = [z.zone_id for z in zones]
            
            O = np.array([z.production for z in zones], dtype=float)
            D = np.array([z.attraction for z in zones], dtype=float)
            
            # Auto-Balance P/A Vectors (Crucial for Furness)
            sum_P = O.sum()
            sum_A = D.sum()
            if abs(sum_P - sum_A) > 0.1:
                target_total = (sum_P + sum_A) / 2.0
                if sum_P > 0: O *= (target_total / sum_P)
                if sum_A > 0: D *= (target_total / sum_A)
                logger.info(f"Auto-balanced P/A to {target_total:.2f} (Diff was {sum_A - sum_P:.2f})")
            
            # Load Count Map
            traffic_counts = uow.traffic_counts.get_by_project(project_id)
            # FIX: Use tc.link.link_id (User ID) instead of tc.link_id (DB PK)
            count_map = {}
            for tc in traffic_counts:
                 if tc.link and tc.link.link_id is not None:
                     count_map[tc.link.link_id] = tc.volume
            
        logger.info(f"Loaded T_prior shape: {T_prior.shape}, Zones: {len(zone_ids)}")

        # 2. Build Assignment Matrix
        if not self.assignment_matrix:
            ass_service = AssignmentService()
            network = ass_service.prepare_network(project_id)
            self.network = network # Cache network
            self.assignment_matrix = self.build_assignment_matrix(network, zone_ids)
        
        # 3. Optimization Init
        T_current = T_prior.copy()
        iteration_history = []
        best_objective = float('inf')
        no_improvement_count = 0
        no_improvement_count = 0
        converged = False
        conv_reason = "Max iterations reached"
        
        # Prep Engine for Forward Pass
        assignment_engine = TrafficAssignment(self.network)
        
        # 4. Loop
        for iteration in range(max_iterations):
            iter_start = time.time()
            
            # Forward Pass: Run Assignment
            result = assignment_engine.run(T_current, zone_ids)
            
            # Error Calculation
            link_errors = []
            model_flows = []
            obs_flows = []
            
            count_links_sorted = sorted(count_map.keys())
            # For gradient computation we ideally need errors for ALL links in assignment matrix order.
            # But assignment matrix row order is based on sorted(network.links.keys()). It must MATCH!
            # My assignment matrix build used: link_ids = sorted(list(network.links.keys()))
            # So I must iterate network links in that exact order.
            
            all_link_ids = sorted(list(self.network.links.keys()))
            link_error_vector = np.zeros(len(all_link_ids))
            
            # DEBUG LOGGING
            if iteration == 0:
                 logger.info(f"DEBUG: Count Map Keys: {list(count_map.keys())[:5]}... (Total {len(count_map)})")
                 logger.info(f"DEBUG: Network Link IDs: {all_link_ids[:5]}... (Total {len(all_link_ids)})")
            
            # Validation flows (only for links with counts)
            for idx, link_id in enumerate(all_link_ids):
                model_vol = result.link_volumes.get(link_id, 0.0)
                obs_vol = count_map.get(link_id)
                
                if obs_vol is not None:
                    error = model_vol - obs_vol
                    link_error_vector[idx] = error # Store in full vector for gradient
                    
                    model_flows.append(model_vol)
                    obs_flows.append(obs_vol)
                else:
                    link_error_vector[idx] = 0.0
            
            # Basic validation check
            if not model_flows:
                logger.warning("No observable flows! Cannot optimize.")
                break
                
            stats = calculate_metrics(np.array(model_flows), np.array(obs_flows))
            
            # Objective (Composite)
            # We need vectors of just the counted validation links
            # model_flows and obs_flows populated above are exactly these
            total_obj, entropy_val, mse_val = self.calculate_total_objective(
                T_current, 
                T_prior, 
                np.array(model_flows), 
                np.array(obs_flows),
                entropy_weight=weights.get('entropy', 1.0),
                counts_weight=weights.get('counts', 1.0)
            )
            
            # Gradient
            gradient = self.compute_gradient(
                T_current, T_prior, link_error_vector, self.assignment_matrix,
                entropy_weight=weights.get("entropy", 1.0),
                counts_weight=weights.get("counts", 1.0)
            )
            gradient_norm = np.linalg.norm(gradient)
            
            # Update Step
            T_current = self.update_step(T_current, gradient, learning_rate, O, D)
            
            # Stats
            iter_stats = IterationStats(
                iteration=iteration,
                # Store total objective
                objective=total_obj, 
                rmse=stats.rmse,
                r_squared=stats.r_squared,
                geh_pass_rate=stats.geh_pass_rate,
                gradient_norm=gradient_norm,
                step_size=learning_rate,
                computation_time=time.time() - iter_start
            )
            iteration_history.append(iter_stats)
            
            if progress_callback:
                progress_callback(iter_stats)
                
            # Convergence Check: Total Objective AND Gradient Norm
            
            check_obj = False
            
            if best_objective == float('inf'):
                best_objective = total_obj
                impr = 1.0
            elif total_obj < best_objective:
                 # Standard monotonic improvement
                 impr = (best_objective - total_obj) / max(abs(best_objective), 1e-9)
                 best_objective = total_obj
                 
                 # If improvement is tiny...
                 if impr < convergence_threshold:
                     check_obj = True
            else:
                 # Objective increased (oscillation or bad step)
                 # Treat as "no improvement"
                 check_obj = True
            
            # STRICT CRITERIA:
            # - Must have small objective improvement (stationary)
            # - AND Gradient norm must be small (local optimum)
            # - GEH Target bypass
            
            target_geh_reached = stats.geh_pass_rate >= 85.0
            
            if target_geh_reached:
                 msg = f"Target GEH reached ({stats.geh_pass_rate:.1f}%) at iter {iteration}"
                 logger.info(msg)
                 converged = True
                 conv_reason = "Target GEH Reached"
                 break
            
            if check_obj and gradient_norm < gradient_threshold:
                 no_improvement_count += 1
                 if no_improvement_count >= 10:
                     logger.info(f"Converged at iter {iteration}. Obj Impr: {float(impr if 'impr' in locals() else 0):.2e}, Grad Norm: {gradient_norm:.2f}")
                     converged = True
                     conv_reason = "Objective Converged"
                     break
            else:
                 no_improvement_count = 0
            
            # Learning Rate Decay
            if iteration > 50 and iteration % 20 == 0:
                learning_rate *= 0.95
                
        # 5. Final Metrics & Result
        # Run final assignment for stats comparison
        prior_result = assignment_engine.run(T_prior, zone_ids)
        prior_flows = []
        for lid in sorted(count_map.keys()): # Order doesn't matter for metrics as long as matched
             prior_flows.append(prior_result.link_volumes.get(lid, 0.0))
        # Need mathing obs flows in same order
        obs_flows_ordered = [count_map[lid] for lid in sorted(count_map.keys())]
        
        prior_stats = calculate_metrics(np.array(prior_flows), np.array(obs_flows_ordered))
        
        final_flows = []
        for lid in sorted(count_map.keys()):
             final_flows.append(result.link_volumes.get(lid, 0.0))
        final_stats = calculate_metrics(np.array(final_flows), np.array(obs_flows_ordered))
        
        improvement_metrics = {
            'rmse_before': prior_stats.rmse,
            'rmse_after': final_stats.rmse,
            'rmse_improvement': ((prior_stats.rmse - final_stats.rmse) / prior_stats.rmse) * 100 if prior_stats.rmse > 0 else 0,
            'geh_pass_before': prior_stats.geh_pass_rate,
            'geh_pass_after': final_stats.geh_pass_rate,
            'r_squared_before': prior_stats.r_squared,
            'r_squared_after': final_stats.r_squared,
            'objective_final': best_objective
        }
        
        return OptimizationResult(
            updated_matrix=T_current,
            converged=converged,
            final_iteration=len(iteration_history),
            final_objective=best_objective,
            iteration_history=iteration_history,
            improvement_metrics=improvement_metrics,
            convergence_reason=conv_reason
        )
        
    # ========================================================================
    # PHASE 6: PERSISTENCE
    # ========================================================================
    
    def save_updated_matrix(
        self,
        project_id: int,
        prior_matrix_id: int,
        updated_matrix: np.ndarray,
        optimization_result: OptimizationResult,
        run_parameters: Optional[Dict] = None
    ) -> int:
        """
        Save optimized OD matrix to database.
        
        Creates new ODMatrix record with:
        - matrix_type = 'updated'
        - method_used = 'maximum_entropy'
        - Stores optimization parameters and results
        
        Args:
            project_id: Project ID
            updated_matrix: Optimized matrix from run_maximum_entropy()
            prior_matrix_id: ID of prior matrix that was updated
            optimization_result: Full optimization results
            
        Returns:
            ID of newly created ODMatrix record
        """
        from od_matrix_app.repositories.unit_of_work import UnitOfWork
        from od_matrix_app.database.models import ODMatrix
        
        with UnitOfWork() as uow:
            # Prepare parameters JSON
            parameters = {
                'run_parameters': run_parameters or {},
                'prior_matrix_id': prior_matrix_id,
                'converged': optimization_result.converged,
                'iterations': optimization_result.final_iteration,
                'final_objective': float(optimization_result.final_objective),
                'rmse_improvement': float(optimization_result.improvement_metrics.get('rmse_improvement', 0.0)),
                'geh_improvement': float(optimization_result.improvement_metrics.get('geh_improvement', 0.0)),
                'metric_history_summary': [
                     {'iter': s.iteration, 'obj': s.objective, 'rmse': s.rmse} 
                     for s in optimization_result.iteration_history[::10]  # Store every 10th for brevity
                ]
            }
            
            # Create ODMatrix object
            od_matrix = ODMatrix(
                project_id=project_id,
                matrix_type='updated',
                method_used='maximum_entropy',
                parameters=parameters
            )
            
            # Set matrix data
            od_matrix.set_matrix_from_numpy(updated_matrix)
            
            uow.od_matrices.add(od_matrix)
            uow.commit()
            
            matrix_id = od_matrix.id
            logger.info(f"Saved updated matrix as ID {matrix_id}")
            
            return matrix_id
