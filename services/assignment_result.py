"""
Assignment Result Data Structure
=================================

Holds network assignment results with comparison to observed counts.
"""

from dataclasses import dataclass
from typing import List, Optional
import numpy as np


@dataclass
class LinkVolumeComparison:
    """Comparison of model vs observed volume for a single link."""

    link_id: int
    link_name: str  # e.g., "Node1 → Node2"
    from_node: str
    to_node: str

    # Volumes
    observed_volume: Optional[float]  # None if no count available
    model_volume: float

    # Metrics (only if observed available)
    difference: Optional[float]  # observed - model
    percent_error: Optional[float]
    geh_statistic: Optional[float]

    @property
    def has_count(self) -> bool:
        """Whether this link has observed traffic count."""
        return self.observed_volume is not None

    @property
    def geh_status(self) -> str:
        """GEH status: 'pass', 'caution', 'fail', or 'no_count'."""
        if not self.has_count or self.geh_statistic is None:
            return "no_count"

        if self.geh_statistic < 5:
            return "pass"
        elif self.geh_statistic < 10:
            return "caution"
        else:
            return "fail"


@dataclass
class AssignmentResult:
    """Complete assignment results for an OD matrix."""

    # Metadata
    project_id: int
    od_matrix_id: int
    od_matrix_name: str  # e.g., "Calibrated (β=0.130)"

    # Link comparisons
    link_comparisons: List[LinkVolumeComparison]

    # Summary statistics
    total_links: int
    links_with_counts: int
    geh_pass_count: int  # GEH < 5
    geh_pass_percentage: float
    average_geh: float
    rmse: float
    r_squared: float

    def get_links_by_status(self, status: str) -> List[LinkVolumeComparison]:
        """
        Filter links by GEH status.

        Args:
            status: 'pass', 'caution', 'fail', or 'no_count'

        Returns:
            Filtered list of link comparisons
        """
        return [lc for lc in self.link_comparisons if lc.geh_status == status]

    def get_links_with_counts(self) -> List[LinkVolumeComparison]:
        """Get only links with observed counts."""
        return [lc for lc in self.link_comparisons if lc.has_count]
