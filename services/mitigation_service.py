"""
Mitigation Service - Automated Bottleneck Analysis & Improvement Suggestions
Based on Indonesian MKJI (Manual Kapasitas Jalan Indonesia) standards
"""
import logging
from typing import List, Dict, Optional
from dataclasses import dataclass
import math

logger = logging.getLogger(__name__)


@dataclass
class MitigationSuggestion:
    """Data class for mitigation suggestion."""
    link_id: int
    link_name: str
    current_volume: float
    current_capacity: float
    current_vc: float
    current_los: str
    target_vc: float  # Usually 0.85
    required_capacity: float
    capacity_deficit: float
    lanes_to_add: int
    improvement_type: str  # "Pelebaran", "Manajemen", "Bypass"
    cost_estimate: float  # Rupiah
    priority: str  # "Tinggi", "Sedang", "Rendah"
    remarks: str


class MitigationService:
    """
    Service for analyzing network congestion and suggesting improvements.
    
    Uses MKJI standards for capacity calculations and cost estimates
    based on Indonesian construction costs.
    """
    
    # MKJI-based lane capacity (veh/hour)
    LANE_CAPACITY = {
        'arterial_2lane': 1500,      # 2/2 UD (undivided)
        'arterial_4lane': 1650,      # 4/2 D (divided)
        'collector_2lane': 1200,     # 2/2 UD
        'collector_4lane': 1350,     # 4/2 D
        'local': 800                 # Local roads
    }
    
    # Cost estimates (Rupiah per lane-km) - 2024 prices
    COST_PER_LANE_KM = {
        'arterial': 5_000_000_000,   # Rp 5 billion per lane-km
        'collector': 3_000_000_000,  # Rp 3 billion per lane-km
        'local': 1_500_000_000       # Rp 1.5 billion per lane-km
    }
    
    # Congestion thresholds
    THRESHOLD_HIGH = 0.85    # V/C > 0.85: Critical
    THRESHOLD_MEDIUM = 0.75  # V/C 0.75-0.85: Warning
    TARGET_VC = 0.75         # Target V/C after improvement
    
    def __init__(self):
        """Initialize MitigationService."""
        pass
    
    def analyze_problem_links(
        self,
        link_volumes: List[Dict],
        threshold: float = THRESHOLD_HIGH
    ) -> List[Dict]:
        """
        Identify links with V/C ratio above threshold.
        
        Args:
            link_volumes: List of dicts with link volume data
            threshold: V/C threshold for problem identification (default: 0.85)
            
        Returns:
            List of problem links sorted by V/C ratio (descending)
        """
        problem_links = [
            link for link in link_volumes
            if link.get('vc_ratio', 0) > threshold
        ]
        
        # Sort by V/C ratio (descending)
        problem_links.sort(key=lambda x: x.get('vc_ratio', 0), reverse=True)
        
        logger.info(
            f"Identified {len(problem_links)} problem links with V/C > {threshold}"
        )
        
        return problem_links
    
    def suggest_improvements(
        self,
        link_volumes: List[Dict],
        target_vc: float = TARGET_VC
    ) -> List[MitigationSuggestion]:
        """
        Generate mitigation suggestions for congested links.
        
        Args:
            link_volumes: List of dicts with link volume data
            target_vc: Target V/C ratio after improvement (default: 0.75)
            
        Returns:
            List of MitigationSuggestion objects
        """
        suggestions = []
        
        # Identify problem links
        problem_links = self.analyze_problem_links(link_volumes)
        
        for link in problem_links:
            try:
                suggestion = self._create_suggestion(link, target_vc)
                suggestions.append(suggestion)
            except Exception as e:
                logger.error(f"Failed to create suggestion for link {link.get('link_id')}: {e}")
                continue
        
        logger.info(f"Generated {len(suggestions)} mitigation suggestions")
        
        return suggestions
    
    def _create_suggestion(
        self,
        link: Dict,
        target_vc: float
    ) -> MitigationSuggestion:
        """
        Create detailed mitigation suggestion for a single link.
        
        Args:
            link: Link data dict
            target_vc: Target V/C ratio
            
        Returns:
            MitigationSuggestion object
        """
        # Extract link data
        link_id = link.get('link_id')
        link_name = link.get('name', f'Link {link_id}')
        volume = link.get('volume_2029', link.get('volume', 0))
        capacity = link.get('capacity', 0)
        vc_ratio = link.get('vc_ratio', 0)
        los = link.get('los', 'F')
        length_km = link.get('length_km', 1.0)
        
        # Calculate required capacity
        required_capacity = volume / target_vc if target_vc > 0 else capacity
        capacity_deficit = required_capacity - capacity
        
        # Determine road type (simplified - can be enhanced with actual data)
        road_type = self._determine_road_type(link)
        
        # Calculate lanes to add
        lane_capacity = self._get_lane_capacity(road_type, capacity)
        lanes_to_add = math.ceil(capacity_deficit / lane_capacity) if lane_capacity > 0 else 1
        
        # Ensure at least 1 lane if deficit exists
        if capacity_deficit > 0 and lanes_to_add < 1:
            lanes_to_add = 1
        
        # Determine improvement type
        improvement_type = self._determine_improvement_type(
            vc_ratio,
            capacity_deficit,
            lanes_to_add
        )
        
        # Estimate cost
        cost_estimate = self._estimate_cost(
            road_type,
            lanes_to_add,
            length_km
        )
        
        # Assign priority
        priority = self._assign_priority(vc_ratio, capacity_deficit, cost_estimate)
        
        # Generate remarks
        remarks = self._generate_remarks(
            link_name,
            vc_ratio,
            target_vc,
            lanes_to_add,
            improvement_type
        )
        
        return MitigationSuggestion(
            link_id=link_id,
            link_name=link_name,
            current_volume=volume,
            current_capacity=capacity,
            current_vc=vc_ratio,
            current_los=los,
            target_vc=target_vc,
            required_capacity=required_capacity,
            capacity_deficit=capacity_deficit,
            lanes_to_add=lanes_to_add,
            improvement_type=improvement_type,
            cost_estimate=cost_estimate,
            priority=priority,
            remarks=remarks
        )
    
    def _determine_road_type(self, link: Dict) -> str:
        """
        Determine road type based on capacity.
        
        Simplified heuristic - can be enhanced with actual road classification data.
        """
        capacity = link.get('capacity', 0)
        
        if capacity >= 3000:
            return 'arterial'
        elif capacity >= 2000:
            return 'collector'
        else:
            return 'local'
    
    def _get_lane_capacity(self, road_type: str, current_capacity: float) -> float:
        """
        Get lane capacity based on road type.
        
        Uses MKJI standards with adjustments based on current capacity.
        """
        if road_type == 'arterial':
            # Check if divided or undivided based on capacity
            if current_capacity >= 3000:
                return self.LANE_CAPACITY['arterial_4lane']
            else:
                return self.LANE_CAPACITY['arterial_2lane']
        elif road_type == 'collector':
            if current_capacity >= 2500:
                return self.LANE_CAPACITY['collector_4lane']
            else:
                return self.LANE_CAPACITY['collector_2lane']
        else:
            return self.LANE_CAPACITY['local']
    
    def _determine_improvement_type(
        self,
        vc_ratio: float,
        capacity_deficit: float,
        lanes_to_add: int
    ) -> str:
        """Determine type of improvement needed."""
        if vc_ratio > 1.2:
            return "Pelebaran Segera + Manajemen Lalu Lintas"
        elif lanes_to_add >= 2:
            return "Pelebaran Jalan (Multi-Lane)"
        elif lanes_to_add == 1:
            return "Pelebaran Jalan (Satu Lajur)"
        elif vc_ratio > 1.0:
            return "Manajemen Lalu Lintas + Micro-Improvement"
        else:
            return "Optimasi Geometrik"
    
    def _estimate_cost(
        self,
        road_type: str,
        lanes_to_add: int,
        length_km: float
    ) -> float:
        """
        Estimate construction cost in Rupiah.
        
        Based on 2024 Indonesian construction costs.
        """
        cost_per_lane_km = self.COST_PER_LANE_KM.get(road_type, 2_000_000_000)
        
        # Base cost
        base_cost = lanes_to_add * length_km * cost_per_lane_km
        
        # Add contingency (20%)
        contingency = base_cost * 0.20
        
        # Add engineering & supervision (15%)
        engineering = base_cost * 0.15
        
        total_cost = base_cost + contingency + engineering
        
        return total_cost
    
    def _assign_priority(
        self,
        vc_ratio: float,
        capacity_deficit: float,
        cost_estimate: float
    ) -> str:
        """
        Assign priority level for mitigation.
        
        Considers congestion severity and cost-benefit.
        """
        # High priority: Critical congestion (V/C > 1.0)
        if vc_ratio > 1.0:
            return "Tinggi"
        
        # Medium priority: High congestion (V/C 0.90-1.0)
        elif vc_ratio >= 0.90:
            return "Sedang"
        
        # Low priority: Moderate congestion (V/C 0.85-0.90)
        else:
            return "Rendah"
    
    def _generate_remarks(
        self,
        link_name: str,
        current_vc: float,
        target_vc: float,
        lanes_to_add: int,
        improvement_type: str
    ) -> str:
        """Generate human-readable remarks."""
        remarks = (
            f"Ruas {link_name} mengalami kongestsi dengan V/C {current_vc:.2f}. "
            f"Diperlukan {improvement_type.lower()} untuk mencapai target V/C {target_vc:.2f}. "
        )
        
        if lanes_to_add > 0:
            remarks += f"Rekomendasi: Tambah {lanes_to_add} lajur."
        
        return remarks
    
    def export_to_dict(
        self,
        suggestions: List[MitigationSuggestion]
    ) -> List[Dict]:
        """
        Convert mitigation suggestions to dict format for export.
        
        Args:
            suggestions: List of MitigationSuggestion objects
            
        Returns:
            List of dicts suitable for Excel/PDF export
        """
        return [
            {
                'link_id': s.link_id,
                'link_name': s.link_name,
                'current_volume': round(s.current_volume, 0),
                'current_capacity': round(s.current_capacity, 0),
                'current_vc': round(s.current_vc, 3),
                'current_los': s.current_los,
                'target_vc': round(s.target_vc, 2),
                'required_capacity': round(s.required_capacity, 0),
                'capacity_deficit': round(s.capacity_deficit, 0),
                'lanes_to_add': s.lanes_to_add,
                'improvement_type': s.improvement_type,
                'cost_estimate': round(s.cost_estimate, 0),
                'cost_estimate_millions': round(s.cost_estimate / 1_000_000, 2),
                'priority': s.priority,
                'remarks': s.remarks
            }
            for s in suggestions
        ]
    
    def get_summary_statistics(
        self,
        suggestions: List[MitigationSuggestion]
    ) -> Dict:
        """
        Get summary statistics for mitigation suggestions.
        
        Returns:
            Dict with summary metrics
        """
        if not suggestions:
            return {
                'total_links': 0,
                'total_cost': 0,
                'total_cost_billions': 0.0,
                'total_lanes': 0,
                'high_priority': 0,
                'medium_priority': 0,
                'low_priority': 0
            }
        
        total_cost = sum(s.cost_estimate for s in suggestions)
        total_lanes = sum(s.lanes_to_add for s in suggestions)
        
        priority_counts = {
            'Tinggi': sum(1 for s in suggestions if s.priority == 'Tinggi'),
            'Sedang': sum(1 for s in suggestions if s.priority == 'Sedang'),
            'Rendah': sum(1 for s in suggestions if s.priority == 'Rendah')
        }
        
        return {
            'total_links': len(suggestions),
            'total_cost': total_cost,
            'total_cost_billions': round(total_cost / 1_000_000_000, 2),
            'total_lanes': total_lanes,
            'high_priority': priority_counts['Tinggi'],
            'medium_priority': priority_counts['Sedang'],
            'low_priority': priority_counts['Rendah']
        }
