"""
Calibration Service
===================

Business logic for gravity model calibration.
Coordinates between computational engine and repositories.
"""

from typing import List, Dict, Tuple, Optional, Any, Callable
import numpy as np
import logging
from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.database.models import Project, Zone, CalibrationHistory, ODMatrix, TrafficCount
from od_matrix_app.database.models import NetworkNode, NetworkLink

# Computational Engine
from od_matrix_app.computational_engine.gravity_model import GravityModel, ImpedanceType
from od_matrix_app.computational_engine.furness_balancing import furness_balance
from od_matrix_app.computational_engine.network_assignment import (
    TransportationNetwork, 
    TrafficAssignment, 
    Node as NetNode, 
    Link as NetLink
)

logger = logging.getLogger(__name__)


class CalibrationService:
    """
    Service for gravity model calibration.
    
    Coordinates computational engine with data persistence.
    """
    
    def prepare_calibration_data(self, project_id: int) -> Dict:
        """
        Load all necessary data for calibration.
        
        Args:
            project_id: Project to calibrate
            
        Returns:
            Dict with all required vectors and network objects
        """
        logger.info(f"Preparing calibration data for project {project_id}")
        
        with UnitOfWork() as uow:
            # 1. Zones (Sorted by ID)
            zones = uow.zones.get_by_project(project_id)
            if len(zones) < 2:
                raise ValueError("Need at least 2 zones for calibration")
            
            zones = sorted(zones, key=lambda z: z.zone_id)
            zone_ids = [z.zone_id for z in zones]
            n_zones = len(zones)
            
            # Vectors
            productions = np.array([z.production for z in zones])
            attractions = np.array([z.attraction for z in zones])
            
            logger.info(f"Loaded {n_zones} zones. Total P={np.sum(productions)}")
            
            # 2. Cost Matrix
            matrices = uow.cost_matrices.get_by_project(project_id)
            cost_matrix_obj = next((m for m in matrices if m.matrix_type == 'distance'), None)
            
            if cost_matrix_obj:
                cost_matrix = cost_matrix_obj.get_matrix_as_numpy()
            else:
                logger.warning("No distance matrix found. Falling back to simple Euclidean.")
                cost_matrix = self._compute_euclidean_cost_matrix(zones)
                
            # 3. Traffic Counts
            counts = uow.traffic_counts.get_by_project(project_id)
            observed_map = {} # {user_link_id: volume}
            
            # 4. Links Map (FK -> UserID)
            links_db = uow.network_links.get_by_project(project_id)
            link_fk_to_user = {l.id: l.link_id for l in links_db}
            
            for tc in counts:
                 if tc.link_id in link_fk_to_user:
                     lid = link_fk_to_user[tc.link_id]
                     observed_map[lid] = tc.volume
            
            logger.info(f"Loaded {len(observed_map)} traffic counts.")
            
            return {
                'productions': productions,
                'attractions': attractions,
                'cost_matrix': cost_matrix,
                'observed_counts': observed_map,
                'zone_ids': zone_ids,
                'n_zones': n_zones
            }

    def _build_network(self, project_id: int) -> TransportationNetwork:
        """Construct TransportationNetwork from database for assignment."""
        tn = TransportationNetwork()
        
        with UnitOfWork() as uow:
            nodes = uow.network_nodes.get_by_project(project_id)
            links = uow.network_links.get_by_project(project_id)
            zones = uow.zones.get_by_project(project_id)
            
            # Helper to find zone_id for a node ref
            zone_ref_map = {z.id: z.zone_id for z in zones}
            
            # Add Nodes
            for n in nodes:
                z_id = zone_ref_map.get(n.zone_id_ref) if n.zone_id_ref else None
                try:
                    tn.add_node(NetNode(
                        id=n.node_id,
                        is_centroid=n.is_centroid,
                        zone_id=z_id,
                        x=n.x or 0.0,
                        y=n.y or 0.0
                    ))
                except ValueError:
                    pass # Ignore duplicate
            
            # Map Node PK -> User ID
            pk_to_user = {n.id: n.node_id for n in nodes}
            
            # Add Links
            for l in links:
                u = pk_to_user.get(l.source_node_id)
                v = pk_to_user.get(l.target_node_id)
                
                if u is not None and v is not None:
                    try:
                        tn.add_link(NetLink(
                            id=l.link_id,
                            u=u,
                            v=v,
                            cost=l.length
                        ))
                    except ValueError:
                        pass
                        
        return tn

    def run_calibration(
        self,
        project_id: int,
        impedance_function: str = 'exponential',
        param_min: float = 0.01,
        param_max: float = 0.30,
        param_step: float = 0.01,
        progress_callback: Optional[Callable] = None
    ) -> Dict[str, Any]:
        """
        Run systematic calibration using Real Loop.
        
        Loop: GravityModel(beta) -> Furness -> Assignment -> Metrics
        """
        logger.info(f"Starting REAL calibration loop: {impedance_function} [{param_min}-{param_max}]")
        
        # 1. Load Data
        data = self.prepare_calibration_data(project_id)
        O = data['productions'].astype(float)
        D = data['attractions'].astype(float)
        C = data['cost_matrix']
        observed_map = data['observed_counts']
        zone_ids = data['zone_ids']
        
        # 1.5 Auto-Balance P/A Vectors (Pre-processing)
        # Furness requires Total P == Total A. In practice, surveys mismatch.
        sum_P = np.sum(O)
        sum_A = np.sum(D)
        
        if abs(sum_P - sum_A) > 0.1:
            diff = sum_A - sum_P
            pct_diff = (diff / sum_P * 100) if sum_P > 0 else 0
            
            logger.warning(f"Production ({sum_P:.2f}) != Attraction ({sum_A:.2f})")
            logger.warning(f"Difference: {diff:.2f} ({pct_diff:.2f}%). Auto-balancing using AVERAGE method.")
            
            target_total = (sum_P + sum_A) / 2.0
            
            # Scale vectors
            if sum_P > 0:
                O = O * (target_total / sum_P)
            if sum_A > 0:
                D = D * (target_total / sum_A)
                
            logger.info(f"Balanced P and A to target total: {target_total:.2f}")

        
        # 2. Build Network
        network = self._build_network(project_id)
        
        # 3. Initialize Engines
        imp_type = ImpedanceType.EXPONENTIAL
        if impedance_function == 'power':
            imp_type = ImpedanceType.POWER
            
        gravity = GravityModel(impedance_type=imp_type)
        assigner = TrafficAssignment(network)
        
        # 4. Search Loop
        # Floating point range safety
        beta_range = np.arange(param_min, param_max + param_step/10.0, param_step)
        calibration_curve = []
        
        best_rmse = float('inf')
        best_beta = None
        best_od_matrix = None
        best_metrics = None
        
        total_steps = len(beta_range)
        
        for i, beta in enumerate(beta_range):
            beta = float(beta)
            
            # A. Gravity Model
            prior_od, _ = gravity.run(
                productions=O,
                attractions=D,
                cost_matrix=C,
                parameter=beta,
                max_iter=10
            )
            
            # B. Furness Balancing
            balanced_res = furness_balance(
                prior_od,
                target_origins=O,
                target_destinations=D,
                max_iter=10
            )
            balanced_od = balanced_res.balanced_matrix
            
            # C. Assignment
            # Ensure balanced_od matches zone_ids order (it does by construction)
            assign_res = assigner.run(balanced_od, zone_ids)
            model_volumes = assign_res.link_volumes
            
            # D. Metrics
            obs_vec = []
            mod_vec = []
            
            # Only compare links where we have counts
            for lid, obs_vol in observed_map.items():
                mod_vol = model_volumes.get(lid, 0.0)
                obs_vec.append(obs_vol)
                mod_vec.append(mod_vol)
                
            metrics = self._calculate_metrics(np.array(mod_vec), np.array(obs_vec))
            
            # Store
            calibration_curve.append({
                'parameter': beta,
                'rmse': metrics['rmse'],
                'r_squared': metrics['r_squared'],
                'geh_pass_rate': metrics['geh_pass_rate'],
                'pct_rmse': metrics['pct_rmse'],
                'avg_trip_length': 0.0 # Could calculate if needed
            })
            
            # check best
            if metrics['rmse'] < best_rmse:
                best_rmse = metrics['rmse']
                best_beta = beta
                best_od_matrix = balanced_od.copy()
                best_metrics = metrics
                
            # Callback
            if progress_callback:
                progress_callback(i + 1, total_steps, beta, metrics)
                
        return {
            'optimal_beta': best_beta,
            'optimal_od_matrix': best_od_matrix,
            'optimal_metrics': best_metrics,
            'calibration_curve': calibration_curve,
            'impedance_function': impedance_function,
            'param_range': (param_min, param_max, param_step)
        }

    def _calculate_metrics(self, model_vols: np.ndarray, obs_vols: np.ndarray) -> Dict[str, float]:
        """Calculate validation metrics."""
        if len(obs_vols) == 0:
            return {'rmse': 0.0, 'r_squared': 0.0, 'pct_rmse': 0.0, 'geh_pass_rate': 0.0}
            
        # RMSE
        mse = np.mean((model_vols - obs_vols)**2)
        rmse = np.sqrt(mse)
        
        # R2
        ss_res = np.sum((model_vols - obs_vols)**2)
        ss_tot = np.sum((obs_vols - np.mean(obs_vols))**2)
        r2 = 1 - (ss_res / ss_tot) if ss_tot > 1e-9 else 0.0
        
        # %RMSE
        mean_obs = np.mean(obs_vols)
        pct_rmse = (rmse / mean_obs * 100) if mean_obs > 1e-9 else 0.0
        
        # GEH
        # GEH = sqrt(2 * (M-O)^2 / (M+O))
        # Handle zeros safely
        denom = model_vols + obs_vols
        numer = 2 * (model_vols - obs_vols)**2
        
        # Avoid division by zero
        valid_mask = denom > 0
        geh = np.zeros_like(model_vols)
        geh[valid_mask] = np.sqrt(numer[valid_mask] / denom[valid_mask])
        
        pass_count = np.sum(geh < 5.0)
        pass_rate = (pass_count / len(geh) * 100)
        
        return {
            'rmse': float(rmse),
            'r_squared': float(r2),
            'pct_rmse': float(pct_rmse),
            'geh_pass_rate': float(pass_rate)
        }

    def _compute_euclidean_cost_matrix(self, zones: List[Zone]) -> np.ndarray:
        """Fallback cost matrix calculation."""
        n = len(zones)
        coords = np.zeros((n, 2))
        for i, z in enumerate(zones):
            coords[i] = [z.centroid_x or 0.0, z.centroid_y or 0.0]
            
        dist = np.zeros((n, n))
        for i in range(n):
            for j in range(n):
                dist[i,j] = np.linalg.norm(coords[i] - coords[j])
        return dist
        
    def save_calibration(self, project_id: int, result: Dict) -> Dict:
        """Persist results."""
        with UnitOfWork() as uow:
            # Save History
            hist = CalibrationHistory(
                project_id=project_id,
                impedance_function=result['impedance_function'],
                cost_measure='distance',
                tested_values=result['calibration_curve'],
                optimal_parameter=result['optimal_beta'],
                optimal_rmse=result['optimal_metrics']['rmse'],
                optimal_r2=result['optimal_metrics']['r_squared'],
                optimal_geh_pass=result['optimal_metrics']['geh_pass_rate']
            )
            uow.calibrations.add(hist)
            uow.commit()
            
            # Need to return dict manually as we just added it
            return hist.to_dict()

