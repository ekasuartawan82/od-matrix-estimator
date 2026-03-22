"""
Forecast Service - Handle forecast-specific operations
Created: 2026-01-14 for Andalalin practitioner requirements
"""
import logging
from typing import Dict, List, Optional
import numpy as np

from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.services.assignment_service import AssignmentService

logger = logging.getLogger(__name__)


class ForecastService:
    """Service for forecast-related operations including link volumes and desire lines."""
    
    def __init__(self, uow: UnitOfWork):
        self.uow = uow
    
    def run_forecast_assignment(
        self, 
        project_id: int, 
        forecast_scenario_id: int,
        assignment_method: str = 'aon',
        peak_hour_factor: float = 0.1
    ) -> Dict:
        """
        Run traffic assignment on forecast matrix and return link volumes with V/C and LOS.
        
        Args:
            project_id: Project ID
            forecast_scenario_id: Forecast scenario ID
            assignment_method: 'aon' or 'ue' (default: 'aon')
            peak_hour_factor: Peak hour scaling factor (default: 0.1)
            
        Returns:
            Dict with:
            - forecast_year: int
            - base_year: int
            - total_trips: float
            - tstt: float
            - link_volumes: List[Dict] with link-level results including V/C and LOS
            - network_metrics: Dict with summary statistics
        """
        logger.info(f"Running forecast assignment for scenario {forecast_scenario_id}")
        
        # Get forecast scenario
        scenario = self.uow.forecast_scenarios.get_by_id(forecast_scenario_id)
        if not scenario:
            raise ValueError(f"Forecast scenario {forecast_scenario_id} not found")
        
        # Get forecast result
        if not scenario.result:
            raise ValueError(f"Forecast scenario {forecast_scenario_id} has no results (not run yet?)")
            
        forecast_matrix = scenario.result.forecasted_matrix
        if not forecast_matrix:
            raise ValueError("Forecast result has no matrix")
        
        logger.info(f"Forecast matrix ID: {forecast_matrix.id}, Method: {assignment_method}")
        
        # Run assignment using AssignmentService
        assignment_service = AssignmentService()
        
        results = assignment_service.run_assignment(
            project_id=project_id,
            od_matrix_id=forecast_matrix.id
        )

        
        logger.info(f"Assignment complete. Processing {len(results.get('link_results', []))} links")
        
        # Extract link volumes with V/C and LOS
        link_volumes = []
        for link_result in results.get('link_results', []):
            link = self.uow.network_links.get_by_link_id(project_id, link_result['link_id'])
            
            if not link:
                logger.warning(f"Link {link_result['link_id']} not found in database")
                continue
            
            volume = link_result.get('modeled', 0)
            vc_ratio = volume / link.capacity if link.capacity > 0 else 0
            los = self._calculate_los(vc_ratio)
            
            link_volumes.append({
                'link_id': link.link_id,
                'from_node': link.source_node_id,
                'to_node': link.target_node_id,
                'name': link.name or f"Link {link.link_id}",
                'length_km': link.length,
                'capacity': link.capacity,
                'volume_2029': volume,  # Using forecast year
                'vc_ratio': vc_ratio,
                'los': los
            })
        
        # Calculate network metrics
        if link_volumes:
            avg_vc = sum(lv['vc_ratio'] for lv in link_volumes) / len(link_volumes)
            max_vc = max(lv['vc_ratio'] for lv in link_volumes)
            congested = sum(1 for lv in link_volumes if lv['vc_ratio'] > 0.85)
        else:
            avg_vc = 0
            max_vc = 0
            congested = 0
        
        network_metrics = {
            'avg_vc': avg_vc,
            'max_vc': max_vc,
            'congested_links': congested
        }
        
        logger.info(f"Network metrics: Avg V/C={avg_vc:.3f}, Max V/C={max_vc:.3f}, Congested={congested}")
        
        return {
            'forecast_year': scenario.target_year,
            'base_year': scenario.base_year,
            'total_trips': results.get('total_trips', 0),
            'tstt': results.get('tstt', 0),
            'link_volumes': link_volumes,
            'network_metrics': network_metrics
        }
    
    def _calculate_los(self, vc_ratio: float) -> str:
        """
        Calculate Level of Service based on V/C ratio using MKJI standards.
        
        Args:
            vc_ratio: Volume/Capacity ratio
            
        Returns:
            LOS grade: 'A', 'B', 'C', 'D', 'E', or 'F'
        """
        if vc_ratio < 0.60:
            return 'A'
        elif vc_ratio < 0.70:
            return 'B'
        elif vc_ratio < 0.80:
            return 'C'
        elif vc_ratio < 0.90:
            return 'D'
        elif vc_ratio < 1.00:
            return 'E'
        else:
            return 'F'
    
    def get_desire_line_data(
        self,
        project_id: int,
        base_matrix_id: int,
        forecast_matrix_id: int
    ) -> List[Dict]:
        """
        Generate desire line data for QGIS visualization.
        
        Compares base matrix vs forecast matrix and includes zone centroid coordinates.
        
        Args:
            project_id: Project ID
            base_matrix_id: Base year matrix ID
            forecast_matrix_id: Forecast year matrix ID
            
        Returns:
            List of dicts with:
            - origin_zone_id, origin_zone_name, origin_x, origin_y
            - destination_zone_id, destination_zone_name, destination_x, destination_y
            - volume_2024, volume_2029, change_absolute, change_percent
            - magnitude (Minor/Medium/Major/Critical)
        """
        logger.info(f"Generating desire line data: base={base_matrix_id}, forecast={forecast_matrix_id}")
        
        # Get matrices
        base_matrix = self.uow.od_matrices.get_by_id(base_matrix_id)
        forecast_matrix = self.uow.od_matrices.get_by_id(forecast_matrix_id)
        
        if not base_matrix or not forecast_matrix:
            raise ValueError("Invalid matrix IDs")
        
        # Get zones with coordinates (MUST be sorted by zone_id to match matrix indices)
        zones = sorted(self.uow.zones.get_by_project(project_id), key=lambda z: z.zone_id)
        zone_info = {
            z.zone_id: {
                'name': z.name,
                'x': z.centroid_x or 0.0,
                'y': z.centroid_y or 0.0
            }
            for z in zones
        }
        
        logger.info(f"Loaded {len(zones)} zones with coordinates")
        
        # Get matrix data as numpy arrays
        base_data = base_matrix.get_matrix_as_numpy()
        forecast_data = forecast_matrix.get_matrix_as_numpy()
        
        if base_data.shape != forecast_data.shape:
            raise ValueError(f"Matrix shape mismatch: base={base_data.shape}, forecast={forecast_data.shape}")
        
        # Build desire lines
        desire_lines = []
        n_zones = base_data.shape[0]
        
        for i in range(n_zones):
            for j in range(n_zones):
                # Skip intrazonal trips
                if i == j:
                    continue
                
                origin_id = zones[i].zone_id
                dest_id = zones[j].zone_id
                
                vol_base = float(base_data[i, j])
                vol_forecast = float(forecast_data[i, j])
                
                # Skip if both volumes are negligible
                if vol_base < 0.1 and vol_forecast < 0.1:
                    continue
                
                # Get zone info
                origin = zone_info.get(origin_id, {})
                dest = zone_info.get(dest_id, {})
                
                # Calculate changes
                change_abs = vol_forecast - vol_base
                change_pct = (change_abs / vol_base * 100) if vol_base > 0 else 0
                
                # Categorize magnitude for visualization
                magnitude = self._categorize_flow_magnitude(vol_forecast)
                
                desire_lines.append({
                    'origin_zone_id': origin_id,
                    'origin_zone_name': origin.get('name', f'Zone {origin_id}'),
                    'origin_x': origin.get('x', 0),
                    'origin_y': origin.get('y', 0),
                    'destination_zone_id': dest_id,
                    'destination_zone_name': dest.get('name', f'Zone {dest_id}'),
                    'destination_x': dest.get('x', 0),
                    'destination_y': dest.get('y', 0),
                    'volume_2024': vol_base,
                    'volume_2029': vol_forecast,
                    'change_absolute': change_abs,
                    'change_percent': change_pct,
                    'magnitude': magnitude
                })
        
        # Sort by forecast volume (descending)
        desire_lines.sort(key=lambda x: x['volume_2029'], reverse=True)
        
        logger.info(f"Generated {len(desire_lines)} desire lines (sorted by volume)")
        
        return desire_lines
    
    def _categorize_flow_magnitude(self, volume: float) -> str:
        """
        Categorize flow magnitude for QGIS styling.
        
        Args:
            volume: Trip volume
            
        Returns:
            Category: 'Minor', 'Medium', 'Major', or 'Critical'
        """
        if volume < 100:
            return 'Minor'
        elif volume < 300:
            return 'Medium'
        elif volume < 600:
            return 'Major'
        else:
            return 'Critical'
