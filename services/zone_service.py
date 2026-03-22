"""
Zone Service
============

Business logic for zone operations.
"""

from typing import List, Optional
from dataclasses import dataclass
from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.database.models import Zone
import logging

logger = logging.getLogger(__name__)


@dataclass
class ZoneInfo:
    """Zone information for display."""

    zone_id: int
    name: str
    zone_type: str
    production: float
    attraction: float
    centroid_x: float
    centroid_y: float


class ZoneService:
    """Service for zone-related operations."""

    def get_zones_for_project(self, project_id: int) -> List[ZoneInfo]:
        """
        Get all zones for a project.

        Args:
            project_id: Project ID

        Returns:
            List of ZoneInfo objects, sorted by zone_id
        """
        with UnitOfWork() as uow:
            zones = uow.zones.get_by_project(project_id)

            # Convert to DTOs
            zone_infos = [
                ZoneInfo(
                    zone_id=z.zone_id,
                    name=z.name,
                    zone_type=z.zone_type,
                    production=z.production,
                    attraction=z.attraction,
                    centroid_x=z.centroid_x,
                    centroid_y=z.centroid_y,
                )
                for z in zones
            ]

            # Sort by zone_id
            zone_infos.sort(key=lambda z: z.zone_id)

            return zone_infos

    def get_zone_statistics(self, project_id: int) -> dict:
        """
        Get summary statistics for project zones.

        Args:
            project_id: Project ID

        Returns:
            Dictionary with statistics
        """
        zones = self.get_zones_for_project(project_id)

        if not zones:
            return {
                "zone_count": 0,
                "total_production": 0,
                "total_attraction": 0,
                "internal_zones": 0,
                "external_zones": 0,
                "balanced": True,
                "imbalance": 0,
            }

        total_production = sum(z.production for z in zones)
        total_attraction = sum(z.attraction for z in zones)
        internal_count = sum(1 for z in zones if z.zone_type == "internal")
        external_count = sum(1 for z in zones if z.zone_type == "external")

        imbalance = abs(total_production - total_attraction)
        # Using 1.0 as tolerance for floating point comparisons
        balanced = imbalance < 1.0

        return {
            "zone_count": len(zones),
            "total_production": total_production,
            "total_attraction": total_attraction,
            "internal_zones": internal_count,
            "external_zones": external_count,
            "balanced": balanced,
            "imbalance": imbalance,
        }

    def add_zone(
        self,
        project_id: int,
        zone_id: int,
        name: str,
        zone_type: str = "internal",
        production: float = 0.0,
        attraction: float = 0.0,
        centroid_x: float = 0.0,
        centroid_y: float = 0.0,
    ) -> ZoneInfo:
        """
        Add new zone to project.

        Args:
            project_id: Project ID
            zone_id: Zone number (must be unique within project)
            name: Zone name
            zone_type: "internal" or "external"
            production: Trip production (non-negative)
            attraction: Trip attraction (non-negative)
            centroid_x: X coordinate (longitude)
            centroid_y: Y coordinate (latitude)

        Returns:
            Created ZoneInfo

        Raises:
            ValueError: If zone_id duplicate or values invalid
        """
        logger.info(f"Adding zone {zone_id} to project {project_id}")

        # Validate inputs
        if production < 0:
            raise ValueError("Production must be non-negative")
        if attraction < 0:
            raise ValueError("Attraction must be non-negative")
        if zone_type not in ["internal", "external"]:
            raise ValueError("Zone type must be 'internal' or 'external'")

        with UnitOfWork() as uow:
            # Check zone_id uniqueness within project
            zones = uow.zones.get_by_project(project_id)
            if any(z.zone_id == zone_id for z in zones):
                raise ValueError(f"Zone ID {zone_id} already exists in project")

            # Create Zone
            zone = Zone(
                project_id=project_id,
                zone_id=zone_id,
                name=name,
                zone_type=zone_type,
                production=production,
                attraction=attraction,
                centroid_x=centroid_x,
                centroid_y=centroid_y,
            )

            uow.zones.add(zone)
            uow.commit()

            return ZoneInfo(
                zone_id=zone.zone_id,
                name=zone.name,
                zone_type=zone.zone_type,
                production=zone.production,
                attraction=zone.attraction,
                centroid_x=zone.centroid_x,
                centroid_y=zone.centroid_y,
            )

    def update_zone(
        self,
        project_id: int,
        zone_id: int,
        name: Optional[str] = None,
        zone_type: Optional[str] = None,
        production: Optional[float] = None,
        attraction: Optional[float] = None,
        centroid_x: Optional[float] = None,
        centroid_y: Optional[float] = None,
    ) -> ZoneInfo:
        """
        Update existing zone.

        Args:
            project_id: Project ID
            zone_id: Zone number to update
            name: New name (optional)
            zone_type: New type (optional)
            production: New production (optional)
            attraction: New attraction (optional)
            centroid_x: New X coordinate (optional)
            centroid_y: New Y coordinate (optional)

        Returns:
            Updated ZoneInfo

        Raises:
            ValueError: If zone not found or values invalid
        """
        logger.info(f"Updating zone {zone_id} in project {project_id}")

        # Validate optional inputs
        if production is not None and production < 0:
            raise ValueError("Production must be non-negative")
        if attraction is not None and attraction < 0:
            raise ValueError("Attraction must be non-negative")
        if zone_type is not None and zone_type not in ["internal", "external"]:
            raise ValueError("Zone type must be 'internal' or 'external'")

        with UnitOfWork() as uow:
            # Get zone by project and zone_id
            # Note: Repository currently gets all zones. This is inefficient but OK for small scale.
            # Ideally repo should have get_by_zone_id(project_id, zone_id)
            zones = uow.zones.get_by_project(project_id)
            zone = next((z for z in zones if z.zone_id == zone_id), None)

            if not zone:
                raise ValueError(f"Zone {zone_id} not found in project {project_id}")

            # Update fields
            if name is not None:
                zone.name = name
            if zone_type is not None:
                zone.zone_type = zone_type
            if production is not None:
                zone.production = production
            if attraction is not None:
                zone.attraction = attraction
            if centroid_x is not None:
                zone.centroid_x = centroid_x
            if centroid_y is not None:
                zone.centroid_y = centroid_y

            uow.zones.update(zone)
            uow.commit()

            return ZoneInfo(
                zone_id=zone.zone_id,
                name=zone.name,
                zone_type=zone.zone_type,
                production=zone.production,
                attraction=zone.attraction,
                centroid_x=zone.centroid_x,
                centroid_y=zone.centroid_y,
            )

    def delete_zone(self, project_id: int, zone_id: int) -> bool:
        """
        Delete zone from project.

        Args:
            project_id: Project ID
            zone_id: Zone number to delete

        Returns:
            True if deleted, False if not found
        """
        logger.info(f"Deleting zone {zone_id} from project {project_id}")

        with UnitOfWork() as uow:
            zones = uow.zones.get_by_project(project_id)
            zone = next((z for z in zones if z.zone_id == zone_id), None)

            if not zone:
                return False

            uow.zones.delete(zone)
            uow.commit()
            return True
