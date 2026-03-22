"""
Assignment Service
==================

Business logic for traffic assignment and validation.
Coordinates loading network, running assignment, and comparing with counts.
"""

from typing import Dict, List, Optional
import numpy as np
import logging
from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.database.models import ValidationResult, TrafficCount
from od_matrix_app.computational_engine.network_assignment import (
    TransportationNetwork, TrafficAssignment, Node as EngineNode, Link as EngineLink
)
from od_matrix_app.computational_engine.validation_metrics import calculate_metrics, calculate_geh

logger = logging.getLogger(__name__)

class AssignmentService:
    """
    Service for running network assignment and validation.
    """
    
    def __init__(self):
        pass
        
    def prepare_network(self, project_id: int) -> TransportationNetwork:
        """
        Load network from database into computational engine format.
        """
        logger.info(f"Loading network for project {project_id}")
        
        network = TransportationNetwork()
        
        with UnitOfWork() as uow:
            nodes = uow.network_nodes.get_by_project(project_id)
            links = uow.network_links.get_by_project(project_id)

            # Option A: Consistent User-Facing IDs
            # 1. Map DB PK -> Zone ID (for determining if a node is a centroid for a zone)
            project_zones = uow.zones.get_by_project(project_id)
            pk_to_zone_node = {z.centroid_node_id: z.zone_id for z in project_zones if z.centroid_node_id}
            
            # Map Zone PK -> Zone ID (User Facing)
            zone_pk_to_id = {z.id: z.zone_id for z in project_zones}
            
            # 2. Build map: node_id (user ID) -> centroid_node_id (DB PK) [Reference]
            node_id_to_pk = {n.node_id: n.id for n in nodes}
            
            # Add Nodes
            for n in nodes:
                # Determine Zone ID:
                # 1. Prefer direct reference on Node (zone_id_ref) - Convert PK to User ID
                # 2. Fallback to Zone -> Centroid Map (pk_to_zone_node)
                zone_id_for_node = None
                
                if n.zone_id_ref and n.zone_id_ref in zone_pk_to_id:
                    zone_id_for_node = zone_pk_to_id[n.zone_id_ref]
                
                # Fallback: Check if this node is pointed to by a zone (Legacy/Reverse check)
                if zone_id_for_node is None and n.is_centroid:
                     zone_id_for_node = pk_to_zone_node.get(n.id)
                
                enode = EngineNode(
                    id=n.node_id,  # User-facing ID (Consistent Namespace)
                    is_centroid=n.is_centroid,
                    zone_id=zone_id_for_node,
                    x=n.x or 0.0,
                    y=n.y or 0.0
                )
                try:
                    network.add_node(enode)
                except ValueError as e:
                    logger.warning(f"Error adding node {n.node_id}: {e}")
            
            # Add Links
            for l in links:
                # EngineLink needs u, v (node IDs) -> DB source_node, target_node keys.
                # DB Link has source_node_id (FK to network_nodes.id), not network_nodes.node_id.
                # We need to map FK to node_id.
                # This requires "eager load" or lookup.
                # Or we can query links with joined nodes.
                # For simplicity, if detailed objects aren't loaded, we might need a map.
                
                # Optimisation: Load all nodes, build map id -> node_id
                # (Assuming 'nodes' list above is complete)
                id_to_node_id = {node.id: node.node_id for node in nodes}
                
                u_id = id_to_node_id.get(l.source_node_id)
                v_id = id_to_node_id.get(l.target_node_id)
                
                if u_id is None or v_id is None:
                    logger.warning(f"Skipping link {l.link_id} due to missing endpoints in map.")
                    continue
                
                elink = EngineLink(
                    id=l.link_id,
                    u=u_id,
                    v=v_id,
                    cost=l.length / max(l.free_flow_speed, 1.0) * 60, # Simple layout: minutes? Or just generalized cost? Engine uses 'cost'.
                    capacity=getattr(l, 'capacity', 99999.0) # Load capacity from DB
                )
                try:
                    network.add_link(elink)
                except ValueError as e:
                    logger.warning(f"Error adding link {l.link_id}: {e}")
                    
        return network

    def run_assignment(
        self, 
        project_id: int, 
        od_matrix_id: int
    ) -> Dict:
        """
        Run assignment logic.
        
        :param params: Optional params dict to match worker signature (for future proofing)
        Returns:
            Dict containing:
            - link_volumes: {link_id: volume}
            - validation_stats: {rmse, r2, geh_pass}
            - link_results: List of comparison dicts
        """
        try:
            logger.info(f"Running assignment for Project {project_id}, Matrix {od_matrix_id}")
            
            # 1. Load Data
            network = self.prepare_network(project_id)
            
            with UnitOfWork() as uow:
                od_matrix_obj = uow.od_matrices.get_by_id(od_matrix_id)
                if not od_matrix_obj:
                    raise ValueError(f"OD Matrix {od_matrix_id} not found")
                
                matrix_data = od_matrix_obj.get_matrix_as_numpy()
                
                # Need zone list that matches matrix indices.
                # Implicitly Project Zones sorted?
                # Matrix generation in Day 24 sorted by Zone ID.
                zones = uow.zones.get_by_project(project_id)
                zones = sorted(zones, key=lambda z: z.zone_id)
                zone_ids = [z.zone_id for z in zones]
                
                # 2. Run Assignment
                assignment = TrafficAssignment(network)
                result = assignment.run(matrix_data, zone_ids)
                
                # Register centroid map correctly in network
                # FIX A Extension: network.centroid_map must be populated for Assignment to work
                # EngineNode constructor doesn't auto-populate network.centroid_map?
                # Actually TransportationNetwork.add_node does IF zone_id provided.
                # But let's verification log it.
                if len(network.centroid_map) != len(zones):
                     logger.warning(f"Assignment Prep: Network centroid map size {len(network.centroid_map)} != Zone count {len(zones)}")
                
                # 3. Compare with Counts
                traffic_counts = uow.traffic_counts.get_by_project(project_id)
                # FIX: Use tc.link.link_id (User ID) instead of tc.link_id (DB PK)
                # Requires that tc.link is loaded (lazy load is fine here)
                count_map = {}
                for tc in traffic_counts:
                    if tc.link and tc.link.link_id is not None:
                         count_map[tc.link.link_id] = tc.volume
                
                # 4. Prepare Results & Metrics
                link_results = []
                
                model_flows = []
                obs_flows = []
                
                # Iterate all links in network (or just those in counts? Usually all for display)
                for link_id in network.links:
                    modeled_vol = result.link_volumes.get(link_id, 0.0)
                    observed_vol = count_map.get(link_id) # None if no count
                    
                    # Calculate Link Stats
                    geh = 0.0
                    error = 0.0
                    pct_error = 0.0
                    
                    if observed_vol is not None:
                        geh = calculate_geh(modeled_vol, observed_vol)
                        error = modeled_vol - observed_vol
                        if observed_vol > 0:
                            pct_error = (error / observed_vol) * 100.0
                        
                        model_flows.append(modeled_vol)
                        obs_flows.append(observed_vol)
                    
                    # Get DB Link object for metadata (Name, From, To)
                    # We could fetch this via repo but that's N+1.
                    # Maybe passing map or simpler struct is fine?
                    # We'll fetch basic info later in UI or rely on what we have.
                    # For now, just return data.
                    
                    link_results.append({
                        'link_id': link_id,
                        'modeled': modeled_vol,
                        'observed': observed_vol, # Can be None
                        'error': error,
                        'geh': geh
                    })
    
                # Calculate Aggregate Stats
                stats = None
                quality_tier = 4
                percent_rmse = 0.0
                
                if model_flows:
                    stats = calculate_metrics(np.array(model_flows), np.array(obs_flows))
                    
                    # Calculate % RMSE
                    mean_obs = np.mean(obs_flows)
                    if mean_obs > 0:
                        percent_rmse = (stats.rmse / mean_obs) * 100.0
                    
                    # Determine Tier (Simple logic)
                    if stats.geh_pass_rate >= 85:
                        quality_tier = 1
                    elif stats.geh_pass_rate >= 75:
                        quality_tier = 2
                    elif stats.geh_pass_rate >= 60:
                        quality_tier = 3
                    else:
                        quality_tier = 4
                else:
                     # No counts, cannot validate
                     stats = None
                     
                # 4. Construct Result Dict
                # CRITICAL: Always return complete dictionary
                return {
                    'link_results': link_results,
                    'stats': stats, # ValidationStats object or None
                    'quality_tier': quality_tier,
                    'percent_rmse': percent_rmse,
                    'total_trips': result.total_trips,
                    'computation_time': result.computation_time,
                    'rmse': stats.rmse if stats else 0.0,
                    'r_squared': stats.r_squared if stats else 0.0,
                    'geh_pass_rate': stats.geh_pass_rate if stats else 0.0,
                    'method': 'aon'
                }
                
        except Exception as e:
            logger.error(f"Assignment failed: {e}", exc_info=True)
            return {
                'link_results': [],
                'stats': None,
                'quality_tier': 0,
                'percent_rmse': 0.0,
                'total_trips': 0,
                'computation_time': 0.0,
                'rmse': 0.0,
                'r_squared': 0.0,
                'geh_pass_rate': 0.0,
                'error': str(e)
            }

    def run_ue_assignment(
        self,
        project_id: int,
        od_matrix_id: int,
        alpha: float = 0.15,
        beta: float = 4.0,
        max_iterations: int = 100,
        gap_tolerance: float = 0.0001,
        peak_hour_factor: Optional[float] = None  # Added safeguard
    ) -> Dict:
        """
        Run User Equilibrium (capacitated) traffic assignment.
        
        IMPORTANT: Standard TNTP capacities are in veh/hour.
        If your OD matrix represents daily demand, you must scale it
        to peak hour using peak_hour_factor (typically 0.08-0.12).
        
        Args:
            project_id: Project identifier
            od_matrix_id: Database ID of the OD Matrix
            alpha: BPR alpha parameter (default 0.15)
            beta: BPR beta parameter (default 4.0)
            max_iterations: Maximum Frank-Wolfe iterations (default 100)
            gap_tolerance: Convergence gap threshold (default 0.0001)
            peak_hour_factor: Scale OD matrix (e.g., 0.10 = 10% peak hour).
                             If None, no scaling applied (assumes matrix
                             already in consistent units with capacities).
        
        Returns:
            Dict containing UEResult stats and link volumes.
        """
        logger.info(f"Running UE assignment for Project {project_id}, Matrix {od_matrix_id}")
        
        # 1. Load Data
        network = self.prepare_network(project_id)
        
        with UnitOfWork() as uow:
            od_matrix_obj = uow.od_matrices.get_by_id(od_matrix_id)
            if not od_matrix_obj:
                raise ValueError(f"OD Matrix {od_matrix_id} not found")
            
            matrix_data = od_matrix_obj.get_matrix_as_numpy()
            
            # Apply scaling if specified
            if peak_hour_factor is not None:
                logger.info(f"Scaling OD matrix by factor {peak_hour_factor} (peak hour adjustment)")
                matrix_data = matrix_data * peak_hour_factor
            
            zones = uow.zones.get_by_project(project_id)
            zones = sorted(zones, key=lambda z: z.zone_id)
            zone_ids = [z.zone_id for z in zones]
            
            # 2. Run UE Assignment
            from od_matrix_app.computational_engine.user_equilibrium import UserEquilibriumAssignment
            ue = UserEquilibriumAssignment(network, alpha=alpha, beta=beta)
            
            result = ue.run(
                od_matrix=matrix_data,
                zone_ids=zone_ids,
                max_iterations=max_iterations,
                gap_tolerance=gap_tolerance,
                verbose=True
            )
            
            # 3. Validation Warnings
            # Check if network is too uncongested (avg V/C < 0.3)
            # We need to compute V/C. UE Result has volumes. Need capacities from UE object.
            v_c_ratios = []
            for lid, vol in result.link_volumes.items():
                cap = ue._capacities.get(lid, 99999.0)
                if cap > 0 and cap < 99999:
                    v_c_ratios.append(vol / cap)
            
            avg_vc = np.mean(v_c_ratios) if v_c_ratios else 0.0
            
            if avg_vc < 0.3:
                logger.warning("=" * 70)
                logger.warning("WARNING: Network is highly uncongested (avg V/C < 0.3)")
                logger.warning("This may indicate:")
                logger.warning("  1. Demand is too low (check peak hour scaling)")
                logger.warning("  2. Capacities are too high (check units)")
                logger.warning("  3. Network is genuinely uncongested (acceptable)")
                logger.warning("=" * 70)
            
            # 3. Calculate Validation Metrics (New)
            stats = None
            quality_tier = 4
            percent_rmse = 0.0
            
            traffic_counts = uow.traffic_counts.get_by_project(project_id)
            if traffic_counts:
                 # Map link_id (User ID) -> Volume
                 count_map = {}
                 for tc in traffic_counts:
                     if tc.link and tc.link.link_id is not None:
                         count_map[tc.link.link_id] = tc.volume
                         
                 model_flows = []
                 obs_flows = []
                 
                 # Enrich link results with Observed
                 # result.link_volumes keys are User IDs
                 for lid, vol in result.link_volumes.items():
                     obs = count_map.get(lid)
                     if obs is not None:
                         model_flows.append(vol)
                         obs_flows.append(obs)
                         
                 if model_flows:
                     # Helper imports
                     from od_matrix_app.computational_engine.validation_metrics import calculate_metrics
                     stats = calculate_metrics(np.array(model_flows), np.array(obs_flows))
                     
                     # Calculate % RMSE
                     mean_obs = np.mean(obs_flows)
                     if mean_obs > 0:
                         percent_rmse = (stats.rmse / mean_obs) * 100.0
                         
                     # Determine Tier
                     if stats.geh_pass_rate >= 85: quality_tier = 1
                     elif stats.geh_pass_rate >= 75: quality_tier = 2
                     elif stats.geh_pass_rate >= 60: quality_tier = 3
                     else: quality_tier = 4

            # 4. Construct Result Dict
            # Need to build link_results list for UI
            link_results = []
            
            # Enrich link results with Observed
            for lid, vol in result.link_volumes.items():
                obs = count_map.get(lid) if 'count_map' in locals() else None
                
                # Calculate V/C
                cap = ue._capacities.get(lid, 99999.0)
                vc = 0.0
                if cap > 0:
                    vc = vol / cap
                    
                # Calculate stat metrics per link
                geh = 0.0
                error = 0.0
                if obs is not None:
                    geh = calculate_geh(vol, obs)
                    error = vol - obs
                
                link_results.append({
                    'link_id': lid,
                    'modeled': vol,
                    'observed': obs,
                    'error': error,
                    'vc_ratio': vc,
                    'capacity': cap,
                    'geh': geh,
                    'time': result.link_costs.get(lid, 0.0)
                })

            # Format similar to run_assignment but adding UE specific metrics
            return {
                'link_results': link_results,
                'link_volumes': result.link_volumes,
                'link_costs': result.link_costs,
                'total_system_travel_time': result.total_system_travel_time,
                'iterations': result.iterations,
                'final_gap': result.final_gap,
                'avg_vc': avg_vc if 'avg_vc' in locals() else 0.0,
                'max_vc': max(v_c_ratios) if 'v_c_ratios' in locals() and v_c_ratios else 0.0,
                'stats': stats, # ValidationStats object
                'quality_tier': quality_tier,
                'percent_rmse': percent_rmse,
                'total_trips': matrix_data.sum(),
                'computation_time': 0.0, # Placeholder or measure
                'rmse': stats.rmse if stats else 0.0,
                'r_squared': stats.r_squared if stats else 0.0,
                'geh_pass_rate': stats.geh_pass_rate if stats else 0.0,
                'method': 'ue'
            }

    def get_available_matrices(self, project_id: int) -> List[Dict]:
        """
        Get all OD matrices available for assignment/update.
        """
        with UnitOfWork() as uow:
            matrices = uow.od_matrices.get_by_project(project_id)
            # Potentially filter?
            # E.g. exclude obsolete? For now return all.
            # Maybe format name?
            
            result = []
            for m in matrices:
                # Construct display name (ODMatrix has no 'name' field)
                # Use method_used if available, else matrix_type
                label = m.method_used or m.matrix_type
                display_name = f"{label} (ID: {m.id})"
                
                result.append({
                    'id': m.id,
                    'name': display_name,
                    'type': m.matrix_type
                })
            return result

    def save_validation(self, od_matrix_id: int, results: Dict) -> Dict:
        """Save assignment/validation results to DB."""
        with UnitOfWork() as uow:
            # Check if validation exists for this matrix, update or create?
            # Usually one validation per matrix or overwrites. Unique constraint on od_matrix_id in ValidationResult model.
            
            existing = uow.validations.get_by_od_matrix(od_matrix_id)
            if existing:
                uow.validations.delete(existing)
                uow.commit() 
            
            # Flatten results for JSON storage
            stats = results.get('stats')
            link_results_json = results.get('link_results', [])
            
            # Simple list of dicts is JSON serializable (if no numpy types)
            # Ensure float conversion
            cleaned_links = []
            for item in link_results_json:
                cleaned_links.append({k: float(v) if isinstance(v, (np.float32, np.float64)) else v for k, v in item.items()})

            val_res = ValidationResult(
                od_matrix_id=od_matrix_id,
                rmse=stats.rmse if stats else 0.0,
                r_squared=stats.r_squared if stats else 0.0,
                geh_pass_percentage=stats.geh_pass_rate if stats else 0.0,
                geh_avg=stats.geh_avg if stats else 0.0,
                geh_max=stats.geh_max if stats else 0.0,
                percent_rmse=results.get('percent_rmse', 0.0),
                quality_tier=results['quality_tier'],
                link_results=cleaned_links
            )
            
            uow.validations.add(val_res)
            uow.commit() # Commit to get ID
            return val_res.to_dict()

