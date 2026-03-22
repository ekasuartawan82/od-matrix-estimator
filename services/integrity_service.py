
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Optional
import logging

from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.database.models import Project

logger = logging.getLogger(__name__)

class Severity(Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"

class Action(Enum):
    NONE = "NONE"
    FIX_CONNECTORS = "FIX_CONNECTORS"
    REMAP_COUNTS = "REMAP_COUNTS"
    REBUILD_CENTROIDS = "REBUILD_CENTROIDS"
    RELOAD_NETWORK = "RELOAD_NETWORK"

@dataclass
class HealthIssue:
    check_name: str
    severity: Severity
    message: str
    action: Action
    details: Dict = field(default_factory=dict)

@dataclass
class HealthReport:
    project_id: int
    issues: List[HealthIssue]
    
    @property
    def is_healthy(self) -> bool:
        return not any(i.severity in [Severity.ERROR, Severity.CRITICAL] for i in self.issues)

    @property
    def critical_error_count(self) -> int:
        return sum(1 for i in self.issues if i.severity == Severity.CRITICAL)

class IntegrityService:
    """
    Enforces System Invariants via read-only checks.
    """
    
    def check_project_health(self, project_id: int) -> HealthReport:
        logger.info(f"Running Integrity Check for Project {project_id}...")
        issues = []
        
        with UnitOfWork() as uow:
            project = uow.projects.get_by_id(project_id)
            if not project:
                return HealthReport(project_id, [HealthIssue("Project Existence", Severity.CRITICAL, "Project not found", Action.NONE)])

            # 1. Zone-Centroid Invariant
            zones = uow.zones.get_by_project(project_id)
            missing_centroids = [z for z in zones if not z.centroid_node_id]
            if missing_centroids:
                issues.append(HealthIssue(
                    check_name="Zone-Centroid Integrity",
                    severity=Severity.ERROR,
                    message=f"{len(missing_centroids)} Zones are missing Centroid Nodes.",
                    action=Action.REBUILD_CENTROIDS,
                    details={"zone_ids": [z.zone_id for z in missing_centroids]}
                ))

            # 2. Connectivity Invariant (Connectors)
            # Check if centroids have links
            # We need to load links to check connectivity
            nodes = uow.network_nodes.get_by_project(project_id)
            links = uow.network_links.get_by_project(project_id)
            
            centroid_nodes = {n.id for n in nodes if n.is_centroid}
            connected_nodes = set()
            for l in links:
                connected_nodes.add(l.source_node_id)
                connected_nodes.add(l.target_node_id)
            
            disconnected_centroids = centroid_nodes - connected_nodes
            
            # Filter actual zones that correspond to these nodes to be precise
            # (Zones are the source of truth for "Active Centroids")
            active_centroid_pks = {z.centroid_node_id for z in zones if z.centroid_node_id}
            disconnected_active = disconnected_centroids.intersection(active_centroid_pks)
            
            if disconnected_active:
                issues.append(HealthIssue(
                    check_name="Network Connectivity",
                    severity=Severity.ERROR,
                    message=f"{len(disconnected_active)} Centroids are isolated (no links).",
                    action=Action.FIX_CONNECTORS
                ))

            # 3. Traffic Count Robustness
            counts = uow.traffic_counts.get_by_project(project_id)
            link_map = {l.id: l for l in links} # PK -> Link
            
            invalid_counts = []
            connector_counts = []
            
            for c in counts:
                if c.link_id not in link_map:
                    invalid_counts.append(c)
                elif link_map[c.link_id].link_type == 'connector':
                    connector_counts.append(c)
            
            if invalid_counts:
                issues.append(HealthIssue(
                    check_name="Traffic Count Validity",
                    severity=Severity.CRITICAL,
                    message=f"{len(invalid_counts)} Traffic Counts reference missing DB Links.",
                    action=Action.RELOAD_NETWORK # Or Remap
                ))
                
            if connector_counts:
                issues.append(HealthIssue(
                    check_name="Traffic Count Logic",
                    severity=Severity.WARNING,
                    message=f"{len(connector_counts)} Traffic Counts are assigned to Virtual Connectors.",
                    action=Action.REMAP_COUNTS
                ))

            # 4. Link Type Check (Sanity)
            # Scan for generic links with huge capacity or undefined type
            # (Optional but good for spotting legacy data issues)
            unknown_links = [l for l in links if l.link_type not in ('road', 'connector')]
            if unknown_links:
                 issues.append(HealthIssue(
                    check_name="Link Schema",
                    severity=Severity.WARNING,
                    message=f"{len(unknown_links)} Links have undefined types.",
                    action=Action.NONE
                ))

        return HealthReport(project_id, issues)
