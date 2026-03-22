"""
Magelang Data Loader
====================

Loads Magelang Andalalin study data into database.
This creates the initial project with zones, network, and traffic counts.
"""

import pandas as pd
import numpy as np
import logging
from pathlib import Path

from od_matrix_app.database.models import (
    Project,
    Zone,
    NetworkNode,
    NetworkLink,
    TrafficCount,
)
from od_matrix_app.repositories.unit_of_work import UnitOfWork

logger = logging.getLogger(__name__)


class MagelangDataLoader:
    """
    Loads Magelang study data from Excel files.

    Expected file structure:
    - zones.xlsx: zone_id, name, centroid_x, centroid_y, production, attraction
    - network.xlsx: link_id, from_node, to_node, length_km, speed_kph
    - traffic_counts.xlsx: link_id, observed_volume
    """

    def __init__(self, data_dir: Path):
        """
        Initialize loader.

        Args:
            data_dir: Directory containing Excel files
        """
        self.data_dir = Path(data_dir)
        if not self.data_dir.exists():
            raise FileNotFoundError(f"Data directory not found: {self.data_dir}")

    def load_complete_project(
        self, project_name: str = "Magelang Andalalin Study"
    ) -> int:
        """
        Load complete Magelang project into database.

        Returns:
            project_id: Database ID of created project
        """
        logger.info(f"Loading project '{project_name}' from {self.data_dir}")

        with UnitOfWork() as uow:
            # 1. Create Project
            project = Project(
                name=project_name,
                location="Magelang, Jawa Tengah",
                project_type="residential",
                analysis_year=2024,
                status="data_loaded",
            )
            project = uow.projects.add(project)
            # Flush to get project.id
            uow.session.flush()
            project_id = project.id
            logger.info(f"Created project with ID: {project_id}")

            # 2. Load Zones
            zones_path = self.data_dir / "zones.xlsx"
            if zones_path.exists():
                logger.info("Loading zones...")
                zones_df = pd.read_excel(zones_path)

                zone_node_map = {}  # zone_id -> (x, y)

                zones_created = []
                for _, row in zones_df.iterrows():
                    z_id = int(row["zone_id"])
                    x = float(row["centroid_x"])
                    y = float(row["centroid_y"])

                    zone = Zone(
                        project_id=project_id,
                        zone_id=z_id,
                        name=row["name"],
                        centroid_x=x,
                        centroid_y=y,
                        production=float(row["production"]),
                        attraction=float(row["attraction"]),
                    )
                    uow.zones.add(zone)
                    zones_created.append(zone)
                    zone_node_map[z_id] = (x, y)

                uow.session.flush()  # Flush to get zone IDs

                # Map zone_id (user) -> zone.id (PK)
                zone_pk_map = {z.zone_id: z.id for z in zones_created}

                logger.info(f"Loaded {len(zones_df)} zones")
            else:
                logger.warning(f"zones.xlsx not found at {zones_path}")

            # 3. Load Network
            net_path = self.data_dir / "network.xlsx"
            if net_path.exists():
                logger.info("Loading network links...")
                net_df = pd.read_excel(net_path)

                # Identify unique nodes
                node_ids = set()
                node_ids.update(net_df["from_node"].unique())
                node_ids.update(net_df["to_node"].unique())

                # Create Nodes
                nodes_created = []
                for nid in node_ids:
                    nid = int(nid)
                    is_centroid = nid in zone_node_map
                    x, y = zone_node_map.get(nid, (0.0, 0.0))

                    # Associate node with zone PK if it is a centroid
                    z_pk_val = zone_pk_map.get(nid) if is_centroid else None

                    node = NetworkNode(
                        project_id=project_id,
                        node_id=nid,
                        is_centroid=is_centroid,
                        zone_id_ref=z_pk_val,
                        x=x,
                        y=y,
                    )
                    uow.session.add(node)
                    nodes_created.append(node)

                uow.session.flush()  # Flush to get Node PKs

                # Map node_id (user) -> node.id (PK)
                node_pk_map = {n.node_id: n.id for n in nodes_created}

                # Create Links
                for _, row in net_df.iterrows():
                    u_user = int(row["from_node"])
                    v_user = int(row["to_node"])

                    u_pk = node_pk_map.get(u_user)
                    v_pk = node_pk_map.get(v_user)

                    if not u_pk or not v_pk:
                        logger.warning(
                            f"Link {row['link_id']}: Node {u_user} or {v_user} not found. Skipping."
                        )
                        continue

                    link = NetworkLink(
                        project_id=project_id,
                        link_id=int(row["link_id"]),
                        source_node_id=u_pk,
                        target_node_id=v_pk,
                        length=float(row["length_km"]),
                        free_flow_speed=float(row["speed_kph"]),
                        capacity=99999.0,  # Default high capacity
                        lanes=1,
                        name=f"Link {u_user}-{v_user}",
                    )
                    uow.session.add(link)

                uow.session.flush()  # Flush links
                # Need link mapping for traffic counts
                link_pk_map = {}
                for l in (
                    uow.session.query(NetworkLink)
                    .filter_by(project_id=project_id)
                    .all()
                ):
                    link_pk_map[l.link_id] = l.id

                logger.info(f"Loaded {len(node_ids)} nodes and {len(net_df)} links")
            # 4. Load Traffic Counts
            counts_path = self.data_dir / "traffic_counts.xlsx"
            if counts_path.exists():
                logger.info("Loading traffic counts...")
                counts_df = pd.read_excel(counts_path)

                for _, row in counts_df.iterrows():
                    l_user_id = int(row["link_id"])
                    l_pk = link_pk_map.get(l_user_id)

                    if not l_pk:
                        logger.warning(
                            f"Count for Link {l_user_id} not found in DB. Skipping."
                        )
                        continue

                    count = TrafficCount(
                        project_id=project_id,
                        link_id=l_pk,
                        count_date=pd.Timestamp("2024-01-01 08:00:00"),
                        volume=float(row["observed_volume"]),
                        name="Imported",
                    )
                    uow.session.add(count)
                logger.info(f"Loaded {len(counts_df)} counts")
            else:
                logger.warning(f"traffic_counts.xlsx not found at {counts_path}")

            uow.commit()

            return project_id
