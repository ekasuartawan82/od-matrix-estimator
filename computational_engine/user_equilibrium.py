"""
User Equilibrium Traffic Assignment
====================================

Implements Frank-Wolfe algorithm for capacitated network assignment.

Mathematical Formulation:
    Minimize Z(x) = Σ_a ∫_0^{x_a} t_a(w) dw
    
    Subject to:
        - Flow conservation: Σ_k f_k^{rs} = T_{rs}
        - Non-negativity: f_k^{rs} ≥ 0
        - Link-path relation: x_a = Σ_{rs} Σ_k δ_{a,k}^{rs} f_k^{rs}

References:
    - Frank & Wolfe (1956): "An algorithm for quadratic programming"
    - LeBlanc et al. (1975): "An efficient approach to solving the road network equilibrium traffic assignment problem"
    - Sheffi (1985): "Urban Transportation Networks"
"""

import numpy as np
import logging
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, field
import time

logger = logging.getLogger(__name__)


@dataclass
class UEResult:
    """User Equilibrium assignment result with diagnostics."""
    
    link_volumes: Dict[int, float]  # link_id -> equilibrium volume
    link_costs: Dict[int, float]    # link_id -> travel time at equilibrium
    total_system_travel_time: float # Σ x_a * t_a(x_a) in vehicle-minutes
    
    # Convergence diagnostics
    iterations: int
    final_gap: float                # Relative gap at convergence
    gap_history: List[float] = field(default_factory=list)
    
    # Performance metrics
    computation_time: float = 0.0   # seconds
    aon_calls: int = 0              # Total AoN assignments performed
    
    # Validation against literature (Sioux Falls)
    expected_tstt: Optional[float] = None
    tstt_error_pct: Optional[float] = None


class UserEquilibriumAssignment:
    """
    User Equilibrium traffic assignment using Frank-Wolfe algorithm.
    
    The Frank-Wolfe method solves the UE problem by iteratively:
        1. Finding descent direction (All-or-Nothing on current costs)
        2. Computing optimal step size (line search)
        3. Moving toward descent direction
        4. Checking convergence (relative gap)
    
    Attributes:
        network: TransportationNetwork with links and nodes
        alpha: BPR α parameter (default 0.15)
        beta: BPR β parameter (default 4)
    """
    
    def __init__(self, network, alpha: float = 0.15, beta: float = 4.0):
        """
        Initialize User Equilibrium assignment.
        
        Args:
            network: TransportationNetwork object from network_assignment module
            alpha: BPR congestion parameter (default 0.15 standard)
            beta: BPR exponent (default 4 standard)
        
        Raises:
            ValueError: If network has no links or invalid parameters
        """
        if not hasattr(network, 'links') or not network.links:
            raise ValueError("Network has no links")
        
        if alpha < 0 or alpha > 1:
            raise ValueError(f"BPR alpha must be in [0,1], got {alpha}")
        
        if beta < 1 or beta > 10:
            raise ValueError(f"BPR beta must be in [1,10], got {beta}")
        
        self.network = network
        self.alpha = alpha
        self.beta = beta
        
        # Precompute free-flow times and capacities
        self._free_flow_times = {}
        self._capacities = {}
        
        for link_id, link in network.links.items():
            # link.cost should already be free-flow time (computed in network loading)
            self._free_flow_times[link_id] = link.cost
            
            # Capacity: use link.capacity if available, else assume uncongested
            self._capacities[link_id] = getattr(link, 'capacity', 99999.0)
        
        logger.info(f"UE initialized: {len(network.links)} links, α={alpha}, β={beta}")
    
    def run(
        self,
        od_matrix: np.ndarray,
        zone_ids: List[int],
        max_iterations: int = 100,
        gap_tolerance: float = 0.0001,
        verbose: bool = True
    ) -> UEResult:
        """
        Run Frank-Wolfe algorithm for User Equilibrium.
        
        Args:
            od_matrix: Origin-destination demand matrix (n_zones × n_zones)
            zone_ids: List of zone IDs corresponding to matrix indices
            max_iterations: Maximum Frank-Wolfe iterations (default 100)
            gap_tolerance: Convergence threshold for relative gap (default 0.0001 = 0.01%)
            verbose: Log progress every 10 iterations
        
        Returns:
            UEResult with equilibrium flows and convergence diagnostics
            
        Algorithm:
            x^0 ← AoN(T, t^0)  # Initialize with free-flow assignment
            
            for k = 1 to max_iterations:
                t^k ← BPR(x^{k-1})           # Update link costs
                y^k ← AoN(T, t^k)            # Find descent direction
                α^k ← argmin Z((1-α)x^{k-1} + αy^k)  # Line search
                x^k ← (1-α^k)x^{k-1} + α^k y^k       # Move
                
                gap^k ← (TSTT(x^k) - TSTT(y^k)) / TSTT(x^k)  # Convergence check
                
                if gap^k < tolerance:
                    break
        """
        start_time = time.time()
        
        if verbose:
            logger.info("=" * 70)
            logger.info("USER EQUILIBRIUM ASSIGNMENT (Frank-Wolfe)")
            logger.info("=" * 70)
            logger.info(f"Demand: {od_matrix.sum():.0f} total trips")
            logger.info(f"Network: {len(self.network.links)} links, {len(self.network.nodes)} nodes")
            logger.info(f"Parameters: max_iter={max_iterations}, gap_tol={gap_tolerance:.6f}")
            logger.info(f"BPR: α={self.alpha}, β={self.beta}")
            logger.info("=" * 70)
        
        # Import AoN assignment (reuse existing implementation)
        from od_matrix_app.computational_engine.network_assignment import TrafficAssignment
        aon_assignment = TrafficAssignment(self.network)
        
        # Step 0: Initialization - AoN on free-flow network
        if verbose: logger.info("Initialization: All-or-Nothing on free-flow network...")
        aon_result = aon_assignment.run(od_matrix, zone_ids)
        x_current = aon_result.link_volumes.copy()
        
        aon_calls = 1
        gap_history = []
        
        # Frank-Wolfe iterations
        iteration = 0
        for i in range(1, max_iterations + 1):
            iteration = i
            
            # Step 1: Update link costs based on current flows
            self._update_link_costs(x_current)
            
            # CRITICAL: Clear AoN cache because link costs changed!
            if hasattr(aon_assignment, 'path_cache'):
                aon_assignment.path_cache.clear()
            
            # Step 2: Direction finding - AoN on updated network
            aon_result = aon_assignment.run(od_matrix, zone_ids)
            y_auxiliary = aon_result.link_volumes
            aon_calls += 1
            
            # Step 3: Line search for optimal step size
            alpha_step = self._line_search(x_current, y_auxiliary)
            
            # Step 4: Move toward auxiliary solution
            x_new = {}
            for link_id in self.network.links:
                x_curr = x_current.get(link_id, 0.0)
                y_aux = y_auxiliary.get(link_id, 0.0)
                x_new[link_id] = (1 - alpha_step) * x_curr + alpha_step * y_aux
            
            # Step 5: Compute relative gap
            gap = self._compute_relative_gap(x_new, y_auxiliary)
            gap_history.append(gap)
            
            # Logging
            if verbose and (iteration % 10 == 0 or iteration == 1 or gap < gap_tolerance):
                tstt = self._compute_tstt(x_new)
                logger.info(f"Iter {iteration:3d}: Gap={gap:.8f}, α={alpha_step:.4f}, TSTT={tstt/1e6:.3f}M")
            
            # Convergence check
            if gap < gap_tolerance:
                if verbose:
                    logger.info("=" * 70)
                    logger.info(f"CONVERGED at iteration {iteration}")
                    logger.info(f"Final gap: {gap:.10f} (tolerance: {gap_tolerance:.10f})")
                    logger.info("=" * 70)
                x_current = x_new
                break
            
            x_current = x_new
        
        else:
            # Max iterations reached without convergence
            if verbose: logger.warning(f"Max iterations ({max_iterations}) reached. Final gap: {gap:.8f}")
        
        # Final cost update
        self._update_link_costs(x_current)
        
        # Compute final metrics
        final_tstt = self._compute_tstt(x_current)
        computation_time = time.time() - start_time
        
        # Get final costs
        link_costs = {lid: self.network.links[lid].cost for lid in x_current}
        
        # Create result
        result = UEResult(
            link_volumes=x_current,
            link_costs=link_costs,
            total_system_travel_time=final_tstt,
            iterations=iteration,
            final_gap=gap_history[-1] if gap_history else gap,
            gap_history=gap_history,
            computation_time=computation_time,
            aon_calls=aon_calls
        )
        
        # Summary
        if verbose:
            logger.info("=" * 70)
            logger.info("EQUILIBRIUM SOLUTION")
            logger.info("=" * 70)
            logger.info(f"Total System Travel Time: {final_tstt/1e6:.4f} million veh-min")
            logger.info(f"Iterations: {iteration}")
            logger.info(f"AoN calls: {aon_calls}")
            logger.info(f"Computation time: {computation_time:.2f} seconds")
            logger.info(f"Final gap: {gap:.10f}")
            logger.info("=" * 70)
        
        return result
    
    def _update_link_costs(self, link_volumes: Dict[int, float]) -> None:
        """
        Update link travel times using BPR function.
        
        BPR Function:
            t_a(x_a) = t_a^0 [1 + α (x_a / c_a)^β]
        
        Where:
            t_a^0: Free-flow travel time
            c_a: Link capacity
            α: Congestion parameter (typically 0.15)
            β: Exponent (typically 4)
        
        Args:
            link_volumes: Current link flows
        """
        for link_id in self.network.links:
            volume = link_volumes.get(link_id, 0.0)
            t0 = self._free_flow_times[link_id]
            capacity = self._capacities[link_id]
            
            # BPR function - GUARDED
            if capacity < 99999.0 and capacity > 0:  # Capacitated link with valid capacity
                ratio = volume / capacity
                congestion_factor = 1.0 + self.alpha * (ratio ** self.beta)
                new_cost = t0 * congestion_factor
            else:  # Uncongested link or zero capacity (fallback to free flow)
                if capacity <= 0 and capacity < 99999.0:
                    logger.warning(f"Link {link_id} has invalid capacity: {capacity}. Using free flow.")
                new_cost = t0
            
            # Update network link cost
            self.network.links[link_id].cost = new_cost
            
            # CRITICAL: Update NetworkX graph weight for shortest path calculation
            link = self.network.links[link_id]
            self.network.graph[link.u][link.v]['weight'] = new_cost
    
    def _line_search(
        self,
        x: Dict[int, float],
        y: Dict[int, float],
        tolerance: float = 1e-6
    ) -> float:
        """
        Find optimal step size α by minimizing objective function.
        
        We want to find:
            α* = argmin_{α∈[0,1]} Z((1-α)x + αy)
        
        Where:
            Z(x) = Σ_a ∫_0^{x_a} t_a(w) dw
        
        Uses golden section search for efficiency.
        
        Args:
            x: Current solution
            y: Auxiliary solution (descent direction)
            tolerance: Line search precision
        
        Returns:
            Optimal step size α ∈ [0, 1]
        """
        # Golden section search
        golden_ratio = 0.618034
        
        alpha_low = 0.0
        alpha_high = 1.0
        
        # Evaluate objective at bounds
        def objective(alpha):
            x_alpha = {
                lid: (1 - alpha) * x.get(lid, 0.0) + alpha * y.get(lid, 0.0)
                for lid in self.network.links
            }
            return self._compute_objective(x_alpha)
        
        # Golden section iterations
        max_ls_iterations = 20
        for _ in range(max_ls_iterations):
            alpha_mid1 = alpha_low + (1 - golden_ratio) * (alpha_high - alpha_low)
            alpha_mid2 = alpha_low + golden_ratio * (alpha_high - alpha_low)
            
            f_mid1 = objective(alpha_mid1)
            f_mid2 = objective(alpha_mid2)
            
            if f_mid1 < f_mid2:
                alpha_high = alpha_mid2
            else:
                alpha_low = alpha_mid1
            
            if abs(alpha_high - alpha_low) < tolerance:
                break
        
        return (alpha_low + alpha_high) / 2.0
    
    def _compute_objective(self, x: Dict[int, float]) -> float:
        """
        Compute objective function Z(x) = Σ_a ∫_0^{x_a} t_a(w) dw
        
        For BPR function, the integral is:
            ∫_0^x t_0[1 + α(w/c)^β] dw = t_0[x + α/(β+1) · x^(β+1) / c^β]
        
        Args:
            x: Link flows
            
        Returns:
            Objective function value
        """
        total = 0.0
        
        for link_id, volume in x.items():
            if volume < 1e-10:  # Skip zero flows
                continue
            
            t0 = self._free_flow_times[link_id]
            capacity = self._capacities[link_id]
            
            if capacity < 99999.0 and capacity > 0:  # Capacitated
                # Integral of BPR: ∫ t_0[1 + α(w/c)^β] dw
                linear_term = t0 * volume
                
                ratio = volume / capacity
                nonlinear_term = (t0 * self.alpha / (self.beta + 1)) * (ratio ** self.beta) * volume
                
                total += linear_term + nonlinear_term
            else:  # Uncongested or invalid capacity
                total += t0 * volume
        
        return total
    
    def _compute_relative_gap(self, x: Dict[int, float], y: Dict[int, float]) -> float:
        """
        Compute relative gap (convergence measure).
        
        Gap = [TSTT(x) - TSTT(y)] / TSTT(x)
        
        Where TSTT = Σ_a x_a · t_a(x_a)
        
        The gap represents how much improvement is possible by moving from x to y.
        Gap = 0 means x = y (equilibrium reached).
        
        Args:
            x: Current solution
            y: Auxiliary solution (AoN on current costs)
            
        Returns:
            Relative gap (non-negative float)
        """
        tstt_x = self._compute_tstt(x)
        tstt_y = sum(
            y.get(lid, 0.0) * self.network.links[lid].cost
            for lid in self.network.links
        )
        
        if tstt_x < 1e-10:
            # If system has essentially zero travel time, we are at equilibrium (empty)
            return 0.0
        
        gap = (tstt_x - tstt_y) / tstt_x
        
        return max(0.0, gap)  # Gap should be non-negative by convexity
    
    def _compute_tstt(self, x: Dict[int, float]) -> float:
        """
        Compute Total System Travel Time.
        
        TSTT = Σ_a x_a · t_a(x_a)
        
        Args:
            x: Link flows
            
        Returns:
            TSTT in vehicle-minutes
        """
        return sum(
            volume * self.network.links[link_id].cost
            for link_id, volume in x.items()
        )
