"""
Comparison Service - Compare Two Forecast Scenarios
Enables "Do Nothing" vs "Do Something" analysis for Andalalin
"""
import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ScenarioMetrics:
    """Data class for scenario-level metrics."""
    scenario_id: int
    scenario_name: str
    forecast_year: int
    base_year: int
    total_trips: float
    avg_vc: float
    max_vc: float
    tstt: float  # Total System Travel Time (vehicle-minutes)
    congested_links: int  # Links with V/C > 0.85


@dataclass
class LinkComparison:
    """Data class for link-level comparison."""
    link_id: int
    link_name: str
    # Scenario 1 data
    volume_s1: float
    capacity: float
    vc_s1: float
    los_s1: str
    # Scenario 2 data
    volume_s2: float
    vc_s2: float
    los_s2: str
    # Deltas
    volume_delta: float
    volume_delta_pct: float
    vc_delta: float
    los_change: str  # e.g., "C→D" or "Stable"


class ComparisonService:
    """
    Service for comparing two forecast scenarios.
    
    Enables impact assessment by comparing "Do Nothing" baseline
    against "Do Something" development scenarios.
    """
    
    def __init__(self, uow):
        """
        Initialize ComparisonService.
        
        Args:
            uow: UnitOfWork instance for database access
        """
        self.uow = uow
    
    def compare_scenarios(
        self,
        scenario1_id: int,
        scenario2_id: int
    ) -> Dict:
        """
        Compare two forecast scenarios comprehensively.
        
        Args:
            scenario1_id: First scenario ID (typically "Do Nothing")
            scenario2_id: Second scenario ID (typically "Do Something")
            
        Returns:
            Dict with:
            - scenario1: ScenarioMetrics for scenario 1
            - scenario2: ScenarioMetrics for scenario 2
            - deltas: Global metric deltas
            - link_comparisons: List of LinkComparison objects
            - summary: Human-readable summary
        """
        logger.info(f"Comparing scenarios {scenario1_id} vs {scenario2_id}")
        
        # Get scenario data
        scenario1 = self.uow.forecast_scenarios.get_by_id(scenario1_id)
        scenario2 = self.uow.forecast_scenarios.get_by_id(scenario2_id)
        
        if not scenario1 or not scenario2:
            raise ValueError(f"Scenario not found: {scenario1_id} or {scenario2_id}")
        
        # Get metrics for both scenarios
        metrics1 = self._get_scenario_metrics(scenario1)
        metrics2 = self._get_scenario_metrics(scenario2)
        
        # Calculate global deltas
        deltas = self._calculate_global_deltas(metrics1, metrics2)
        
        # Get link-level comparisons
        link_comparisons = self._compare_link_volumes(
            scenario1.project_id,
            scenario1_id,
            scenario2_id
        )
        
        # Generate summary
        summary = self._generate_summary(metrics1, metrics2, deltas, link_comparisons)
        
        logger.info(f"Comparison complete: {len(link_comparisons)} links analyzed")
        
        return {
            'scenario1': self._metrics_to_dict(metrics1),
            'scenario2': self._metrics_to_dict(metrics2),
            'deltas': deltas,
            'link_comparisons': [self._link_comparison_to_dict(lc) for lc in link_comparisons],
            'summary': summary
        }
    
    def _get_scenario_metrics(self, scenario) -> ScenarioMetrics:
        """
        Extract metrics for a single scenario.
        
        Args:
            scenario: ForecastScenario object
            
        Returns:
            ScenarioMetrics object
        """
        # Get assignment results from most recent simulation
        simulation = scenario.simulations[-1] if scenario.simulations else None
        
        if not simulation:
            raise ValueError(f"No simulation results for scenario {scenario.id}")
        
        # Calculate metrics from link results
        link_results = simulation.link_results
        
        if not link_results:
            raise ValueError(f"No link results for scenario {scenario.id}")
        
        # Calculate aggregate metrics
        total_trips = sum(lr.modeled for lr in link_results) / 2  # Divide by 2 to avoid double-counting
        
        # Calculate V/C ratios
        vc_ratios = []
        congested_count = 0
        
        for lr in link_results:
            link = self.uow.network_links.get_by_link_id(scenario.project_id, lr.link_id)
            if link and link.capacity > 0:
                vc = lr.modeled / link.capacity
                vc_ratios.append(vc)
                if vc > 0.85:
                    congested_count += 1
        
        avg_vc = sum(vc_ratios) / len(vc_ratios) if vc_ratios else 0
        max_vc = max(vc_ratios) if vc_ratios else 0
        
        # Get TSTT (Total System Travel Time) from simulation
        tstt = simulation.tstt or 0
        
        return ScenarioMetrics(
            scenario_id=scenario.id,
            scenario_name=scenario.name,
            forecast_year=scenario.target_year,
            base_year=scenario.base_year,
            total_trips=total_trips,
            avg_vc=avg_vc,
            max_vc=max_vc,
            tstt=tstt,
            congested_links=congested_count
        )
    
    def _calculate_global_deltas(
        self,
        metrics1: ScenarioMetrics,
        metrics2: ScenarioMetrics
    ) -> Dict:
        """
        Calculate deltas between two scenarios' global metrics.
        
        Args:
            metrics1: ScenarioMetrics for scenario 1
            metrics2: ScenarioMetrics for scenario 2
            
        Returns:
            Dict with absolute and percentage deltas
        """
        def calc_delta(val1, val2):
            """Calculate absolute and percentage delta."""
            delta_abs = val2 - val1
            delta_pct = (delta_abs / val1 * 100) if val1 > 0 else 0
            return delta_abs, delta_pct
        
        trips_delta, trips_pct = calc_delta(metrics1.total_trips, metrics2.total_trips)
        vc_delta, vc_pct = calc_delta(metrics1.avg_vc, metrics2.avg_vc)
        max_vc_delta, max_vc_pct = calc_delta(metrics1.max_vc, metrics2.max_vc)
        tstt_delta, tstt_pct = calc_delta(metrics1.tstt, metrics2.tstt)
        congested_delta = metrics2.congested_links - metrics1.congested_links
        
        return {
            'trips_delta': trips_delta,
            'trips_delta_pct': trips_pct,
            'avg_vc_delta': vc_delta,
            'avg_vc_delta_pct': vc_pct,
            'max_vc_delta': max_vc_delta,
            'max_vc_delta_pct': max_vc_pct,
            'tstt_delta': tstt_delta,
            'tstt_delta_pct': tstt_pct,
            'congested_delta': congested_delta
        }
    
    def _compare_link_volumes(
        self,
        project_id: int,
        scenario1_id: int,
        scenario2_id: int
    ) -> List[LinkComparison]:
        """
        Compare link volumes between two scenarios.
        
        Args:
            project_id: Project ID
            scenario1_id: First scenario ID
            scenario2_id: Second scenario ID
            
        Returns:
            List of LinkComparison objects
        """
        # Get scenarios
        scenario1 = self.uow.forecast_scenarios.get_by_id(scenario1_id)
        scenario2 = self.uow.forecast_scenarios.get_by_id(scenario2_id)
        
        # Get link results from most recent simulations
        sim1 = scenario1.simulations[-1] if scenario1.simulations else None
        sim2 = scenario2.simulations[-1] if scenario2.simulations else None
        
        if not sim1 or not sim2:
            raise ValueError("Missing simulation results")
        
        # Build link result dictionaries
        results1 = {lr.link_id: lr for lr in sim1.link_results}
        results2 = {lr.link_id: lr for lr in sim2.link_results}
        
        # Compare all links
        comparisons = []
        
        for link_id in results1.keys():
            if link_id not in results2:
                logger.warning(f"Link {link_id} missing in scenario 2")
                continue
            
            # Get link data
            link = self.uow.network_links.get_by_link_id(project_id, link_id)
            if not link:
                logger.warning(f"Link {link_id} not found in database")
                continue
            
            # Get volumes and calculate V/C
            vol1 = results1[link_id].modeled
            vol2 = results2[link_id].modeled
            
            capacity = link.capacity
            vc1 = vol1 / capacity if capacity > 0 else 0
            vc2 = vol2 / capacity if capacity > 0 else 0
            
            # Calculate LOS
            los1 = self._calculate_los(vc1)
            los2 = self._calculate_los(vc2)
            
            # Calculate deltas
            vol_delta = vol2 - vol1
            vol_delta_pct = (vol_delta / vol1 * 100) if vol1 > 0 else 0
            vc_delta = vc2 - vc1
            
            # LOS change
            if los1 == los2:
                los_change = "Stable"
            else:
                los_change = f"{los1}→{los2}"
            
            comparisons.append(LinkComparison(
                link_id=link_id,
                link_name=link.name or f"Link {link_id}",
                volume_s1=vol1,
                capacity=capacity,
                vc_s1=vc1,
                los_s1=los1,
                volume_s2=vol2,
                vc_s2=vc2,
                los_s2=los2,
                volume_delta=vol_delta,
                volume_delta_pct=vol_delta_pct,
                vc_delta=vc_delta,
                los_change=los_change
            ))
        
        # Sort by absolute volume delta (descending)
        comparisons.sort(key=lambda x: abs(x.volume_delta), reverse=True)
        
        logger.info(f"Link comparison complete: {len(comparisons)} links")
        
        return comparisons
    
    def _calculate_los(self, vc_ratio: float) -> str:
        """
        Calculate Level of Service based on V/C ratio.
        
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
    
    def _generate_summary(
        self,
        metrics1: ScenarioMetrics,
        metrics2: ScenarioMetrics,
        deltas: Dict,
        link_comparisons: List[LinkComparison]
    ) -> Dict:
        """
        Generate human-readable summary of comparison.
        
        Returns:
            Dict with summary statistics and text
        """
        # Count significant changes
        significant_increases = sum(
            1 for lc in link_comparisons 
            if lc.volume_delta_pct > 10  # >10% increase
        )
        
        significant_decreases = sum(
            1 for lc in link_comparisons 
            if lc.volume_delta_pct < -10  # >10% decrease
        )
        
        # Count LOS degradations
        los_degradations = sum(
            1 for lc in link_comparisons 
            if lc.los_change not in ["Stable", ""] and 
               lc.los_change.split("→")[0] < lc.los_change.split("→")[1]
        )
        
        # Generate summary text
        summary_text = (
            f"Perbandingan {metrics1.scenario_name} vs {metrics2.scenario_name}:\n\n"
            f"Perubahan Global:\n"
            f"• Total Trips: {deltas['trips_delta']:+.0f} ({deltas['trips_delta_pct']:+.1f}%)\n"
            f"• Rata-rata V/C: {deltas['avg_vc_delta']:+.3f} ({deltas['avg_vc_delta_pct']:+.1f}%)\n"
            f"• V/C Maksimum: {deltas['max_vc_delta']:+.3f} ({deltas['max_vc_delta_pct']:+.1f}%)\n"
            f"• TSTT: {deltas['tstt_delta']:+.0f} veh-min ({deltas['tstt_delta_pct']:+.1f}%)\n"
            f"• Ruas Terkongestsi: {deltas['congested_delta']:+d} ruas\n\n"
            f"Dampak Ruas:\n"
            f"• Kenaikan signifikan (>10%): {significant_increases} ruas\n"
            f"• Penurunan signifikan (>10%): {significant_decreases} ruas\n"
            f"• Degradasi LOS: {los_degradations} ruas\n"
        )
        
        return {
            'text': summary_text,
            'significant_increases': significant_increases,
            'significant_decreases': significant_decreases,
            'los_degradations': los_degradations,
            'total_links_compared': len(link_comparisons)
        }
    
    def _metrics_to_dict(self, metrics: ScenarioMetrics) -> Dict:
        """Convert ScenarioMetrics to dict."""
        return {
            'scenario_id': metrics.scenario_id,
            'scenario_name': metrics.scenario_name,
            'forecast_year': metrics.forecast_year,
            'base_year': metrics.base_year,
            'total_trips': metrics.total_trips,
            'avg_vc': metrics.avg_vc,
            'max_vc': metrics.max_vc,
            'tstt': metrics.tstt,
            'congested_links': metrics.congested_links
        }
    
    def _link_comparison_to_dict(self, lc: LinkComparison) -> Dict:
        """Convert LinkComparison to dict."""
        return {
            'link_id': lc.link_id,
            'link_name': lc.link_name,
            'volume_s1': lc.volume_s1,
            'capacity': lc.capacity,
            'vc_s1': lc.vc_s1,
            'los_s1': lc.los_s1,
            'volume_s2': lc.volume_s2,
            'vc_s2': lc.vc_s2,
            'los_s2': lc.los_s2,
            'volume_delta': lc.volume_delta,
            'volume_delta_pct': lc.volume_delta_pct,
            'vc_delta': lc.vc_delta,
            'los_change': lc.los_change
        }
    
    def get_top_impacts(
        self,
        link_comparisons: List[LinkComparison],
        n: int = 20
    ) -> List[LinkComparison]:
        """
        Get top N links with largest volume changes.
        
        Args:
            link_comparisons: List of LinkComparison objects
            n: Number of top links to return
            
        Returns:
            List of top N LinkComparison objects
        """
        # Already sorted by absolute volume delta in _compare_link_volumes
        return link_comparisons[:n]
