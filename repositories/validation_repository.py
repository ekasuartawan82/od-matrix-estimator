"""
repositories/validation_repository.py
Validation results data access.
"""

from typing import List, Optional, Dict, Any
import json
from sqlalchemy import desc
from od_matrix_app.database.models import ValidationResult
from .base import BaseRepository


class ValidationRepository(BaseRepository[ValidationResult]):
    """Repository for Validation Result entities."""

    def __init__(self, session=None):
        super().__init__(ValidationResult, session)

    def save_from_stats(
        self, od_matrix_id: int, validation_stats: dict, link_results: List[dict]
    ) -> ValidationResult:
        """
        Save validation results with automatic quality tier calculation.

        Args:
            od_matrix_id: ID of OD matrix being validated
            validation_stats: Dict with overall metrics:
                {
                    'rmse': float,
                    'r_squared': float,
                    'geh_pass_percentage': float,
                    'geh_avg': float (optional),
                    'geh_max': float (optional),
                    'percent_rmse': float (optional)
                }
            link_results: List of per-link comparisons:
                [
                    {
                        'link_id': int,
                        'observed': float,
                        'modeled': float,
                        'error': float,
                        'percent_error': float,
                        'geh': float,
                        'status': str
                    },
                    ...
                ]

        Returns:
            ValidationResult: Saved entity with auto-calculated tier
        """
        # Calculate quality tier from validation_stats
        quality_tier = self._calculate_tier(
            validation_stats.get("geh_pass_percentage", 0.0),
            validation_stats.get("r_squared", 0.0),
        )

        # Create ValidationResult entity
        validation = ValidationResult(
            od_matrix_id=od_matrix_id,
            rmse=validation_stats["rmse"],
            r_squared=validation_stats["r_squared"],
            geh_pass_percentage=validation_stats["geh_pass_percentage"],
            geh_avg=validation_stats.get("geh_avg"),
            geh_max=validation_stats.get("geh_max"),
            percent_rmse=validation_stats.get("percent_rmse"),
            # Deserialize if it's already a string? No, type hint says List[dict], sqlalchemy handles JSON field.
            # But wait, models.py defines link_results as JSON type, which in SQLite might need simplejson or auto-serialization
            # SQLAlchemy JSON type handles dict/list automatically.
            link_results=link_results,
            quality_tier=quality_tier,
        )

        return self.add(validation)

    def _calculate_tier(self, geh_pass_pct: float, r_squared: float) -> int:
        """
        Calculate quality tier based on PRD criteria.

        Tier 1: GEH >= 85% AND R2 >= 0.90
        Tier 2: GEH >= 75% AND R2 >= 0.85
        Tier 3: GEH >= 65% AND R2 >= 0.75
        Tier 4: Below thresholds
        """
        # Start from strictest tier and work down
        # Ensure we handle slightly below thresholds floating point issues if needed, but strictly per PRD:
        if geh_pass_pct >= 85.0 and r_squared >= 0.90:
            return 1
        elif geh_pass_pct >= 75.0 and r_squared >= 0.85:
            return 2
        elif geh_pass_pct >= 65.0 and r_squared >= 0.75:
            return 3
        else:
            return 4

    def get_by_od_matrix(self, od_matrix_id: int) -> Optional[ValidationResult]:
        """Get validation result for specific OD matrix."""
        return (
            self._session.query(ValidationResult)
            .filter(ValidationResult.od_matrix_id == od_matrix_id)
            .first()
        )

    def get_by_quality_tier(self, tier: int) -> List[ValidationResult]:
        """
        Get all validations with specific quality tier.
        Ordered by validation_timestamp DESC.
        """
        return (
            self._session.query(ValidationResult)
            .filter(ValidationResult.quality_tier == tier)
            .order_by(ValidationResult.validation_timestamp.desc())
            .all()
        )

    def get_passing_validations(
        self, min_geh_pass: float = 85.0
    ) -> List[ValidationResult]:
        """
        Get validations meeting minimum GEH pass threshold.
        Ordered by geh_pass_percentage DESC.
        """
        return (
            self._session.query(ValidationResult)
            .filter(ValidationResult.geh_pass_percentage >= min_geh_pass)
            .order_by(ValidationResult.geh_pass_percentage.desc())
            .all()
        )

    def get_link_statistics(self, validation_id: int) -> dict:
        """
        Extract statistics from link-level results.

        Returns:
            Dict with link statistics:
            {
                'total_links': int,
                'pass_count': int,
                'caution_count': int,
                'fail_count': int,
                'worst_link': dict,  # Link with highest GEH
                'best_link': dict    # Link with lowest GEH
            }
        """
        validation = self.get_by_id(validation_id)
        if not validation or not validation.link_results:
            return None

        links = validation.link_results
        # If it's stored as JSON string in some backends, might need parsing.
        # But SQLAlchemy JSON type usually returns list/dict python objects.
        if isinstance(links, str):
            links = json.loads(links)

        total = len(links)
        pass_count = sum(1 for l in links if l.get("status") == "pass")
        caution_count = sum(1 for l in links if l.get("status") == "caution")
        fail_count = sum(1 for l in links if l.get("status") == "fail")

        # Find worst and best link by GEH
        # Handle empty lists
        worst_link = None
        best_link = None

        if total > 0:
            # Sort by GEH descending
            sorted_links = sorted(links, key=lambda x: x.get("geh", 0.0), reverse=True)
            worst_link = sorted_links[0]
            best_link = sorted_links[-1]

        return {
            "total_links": total,
            "pass_count": pass_count,
            "caution_count": caution_count,
            "fail_count": fail_count,
            "worst_link": worst_link,
            "best_link": best_link,
        }
