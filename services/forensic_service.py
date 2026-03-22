
import logging
import json
import os
import shutil
import datetime
from pathlib import Path
from typing import Dict, Any, List
from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.services.network_service import NetworkService

logger = logging.getLogger(__name__)

class ForensicService:
    """
    Service for auditability, snapshots, and guardrail verification.
    """

    def update_project_metadata(self, project_id: int, key: str, value: Any):
        """Update a specific key in project.meta_info"""
        with UnitOfWork() as uow:
            project = uow.projects.get_by_id(project_id)
            if not project:
                return
            
            # Initialize if None
            meta = project.meta_info if project.meta_info else {}
            if isinstance(meta, str):
                try:
                    meta = json.loads(meta)
                except:
                    meta = {}
            
            # Update
            meta[key] = value
            
            # Save (SQLAlchemy handles JSON mutation tracking usually, but reassigning helps)
            project.meta_info = meta # Depending on dialect, might need explicit flag_modified
            uow.projects.update(project)
            uow.commit()
            logger.info(f"Updated Project {project_id} metadata: {key}={value}")

    def verify_connector_physics(self, project_id: int) -> List[str]:
        """
        Guardrail: Ensure connectors have realistic costs.
        Returns list of warnings.
        """
        warnings = []
        ns = NetworkService()
        
        with UnitOfWork() as uow:
            links = uow.network_links.get_by_project(project_id)
            connectors = [l for l in links if l.link_type == 'connector']
            
            if not connectors:
                return ["No connectors found."]
                
            for c in connectors:
                issues = []
                if c.length > 0.5: # > 500m is suspicious for a centroid connector
                    issues.append(f"Length {c.length}km too long")
                if c.free_flow_speed > 60: # > 60km/h is fast for access
                    issues.append(f"Speed {c.free_flow_speed}km/h too fast")
                if c.capacity < 1000: # Should be high capacity
                    issues.append(f"Capacity {c.capacity} too low")
                    
                if issues:
                    warnings.append(f"Connector {c.link_id}: " + ", ".join(issues))
                    
        return warnings

    def export_forensic_snapshot(self, project_id: int, output_dir: str) -> str:
        """
        Export a full forensic snapshot:
        - DB file (copy)
        - Metadata JSON
        - Diagnostics Report
        
        Returns path to the snapshot zip.
        """
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        snapshot_name = f"forensic_snapshot_p{project_id}_{timestamp}"
        snapshot_path = Path(output_dir) / snapshot_name
        snapshot_path.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Creating forensic snapshot at {snapshot_path}")
        
        # 1. Copy DB
        # Assuming single DB for now, or we find it via config
        # Best guess from CWD
        db_path = Path(os.getcwd()) / "od_matrix.db"
        if db_path.exists():
            shutil.copy2(db_path, snapshot_path / "od_matrix.db")
            
        # 2. Metadata Dump
        with UnitOfWork() as uow:
            project = uow.projects.get_by_id(project_id)
            zones = uow.zones.get_by_project(project_id)
            nodes = uow.network_nodes.get_by_project(project_id)
            links = uow.network_links.get_by_project(project_id)
            
            meta_dump = {
                "project": {
                    "id": project.id,
                    "name": project.name,
                    "meta_info": project.meta_info
                },
                "stats": {
                    "zones": len(zones),
                    "nodes": len(nodes),
                    "links": len(links),
                    "connectors": len([l for l in links if l.link_type == 'connector'])
                },
                "guardrails": self.verify_connector_physics(project_id)
            }
            
            with open(snapshot_path / "metadata.json", "w") as f:
                json.dump(meta_dump, f, indent=2)
                
        # 3. Zip it
        zip_path = shutil.make_archive(str(snapshot_path), 'zip', snapshot_path)
        
        # Cleanup folder
        shutil.rmtree(snapshot_path)
        
        return zip_path
