
import logging
from typing import List, Tuple
import math
from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.database.models import NetworkLink, NetworkNode, Zone

logger = logging.getLogger(__name__)

class NetworkService:
    """
    Service for low-level network operations and invariant enforcement.
    Specifically handles Connector logic.
    """
    
    # Configuration for Connectors
    CONNECTOR_SPEED = 30.0  # km/h
    CONNECTOR_LENGTH = 0.1  # km
    CONNECTOR_CAPACITY = 9999.0
    
    # ID Namespaces
    CENTROID_ID_OFFSET = 100000
    CONNECTOR_ID_OFFSET = 10000000


    def ensure_connectors(
        self, 
        project_id: int,
        num_connectors: int = 2,
        max_distance_m: float = 2000.0,
        connector_speed_kmh: float = 40.0,
        connector_capacity: float = 9999.0,
        link_type: str = "centroid_connector"
    ) -> int:
        """
        Enforce Connectivity Invariant:
        Every Zone Centroid MUST be connected to the network.
        
        Args:
            project_id: Project to repair
            num_connectors: Number of nearest nodes to connect to (min 1)
            max_distance_m: Max search radius in meters
            connector_speed_kmh: Speed for connector links
            connector_capacity: Capacity for connector links
            link_type: Link type identifier

        Returns:
            Number of connectors created.
        """
        logger.info(f"Ensuring connectors for Project {project_id} (N={num_connectors}, R={max_distance_m}m)...")
        created_count = 0
        total_centroids = 0
        connected_centroids = 0
        
        with UnitOfWork() as uow:
            # 1. Load Scope
            zones = uow.zones.get_by_project(project_id)
            nodes = uow.network_nodes.get_by_project(project_id)
            links = uow.network_links.get_by_project(project_id)
            
            # Map existing links
            existing_links = {
                (l.source_node_id, l.target_node_id): l 
                for l in links
            }
            
            # Use only Road nodes as candidates
            road_nodes = [n for n in nodes if not n.is_centroid]
            if not road_nodes:
                logger.error("No road nodes found in project! Cannot create connectors.")
                return 0

            for zone in zones:
                if not zone.centroid_node_id:
                    logger.warning(f"Zone {zone.zone_id} has no centroid node! Skipping.")
                    continue
                
                total_centroids += 1
                centroid_pk = zone.centroid_node_id
                centroid_node = next((n for n in nodes if n.id == centroid_pk), None)
                
                if not centroid_node:
                    logger.error(f"Centroid Node PK {centroid_pk} for Zone {zone.zone_id} not found in nodes list!")
                    continue

                # 2. Find Nearest Anchors (up to num_connectors)
                candidates = self._find_nearest_nodes(centroid_node, road_nodes, k=num_connectors)
                
                connections_made = 0
                for cand_node, dist in candidates:
                    if dist > max_distance_m:
                        logger.warning(f"Zone {zone.zone_id}: Nearest node {cand_node.node_id} is too far ({dist:.1f}m > {max_distance_m}m). Skipping.")
                        continue
                        
                    # 3. Create Connectors (Bi-Directional)
                    # ID Strategy: 10M + (zone_id * 100) + connection_index (0..99)
                    # We need unique IDs for multiple connections. 
                    # E.g. connection 0 (out), 1 (in). connection 2 (out), 3 (in).
                    
                    base_idx = connections_made * 2 # 0, 2, 4...
                    
                    # Connector Out: Centroid -> Network
                    cid_out = self.CONNECTOR_ID_OFFSET + (zone.zone_id * 100) + base_idx + 1
                    
                    if (centroid_pk, cand_node.id) not in existing_links:
                        new_link_out = NetworkLink(
                            project_id=project_id,
                            link_id=cid_out, 
                            name=f"Conn Z{zone.zone_id}->N{cand_node.node_id}",
                            link_type=link_type,
                            source_node_id=centroid_pk,
                            target_node_id=cand_node.id,
                            length=dist / 1000.0, # Convert m to km
                            free_flow_speed=connector_speed_kmh,
                            capacity=connector_capacity,
                            lanes=1
                        )
                        uow.network_links.add(new_link_out)
                        existing_links[(centroid_pk, cand_node.id)] = new_link_out
                        created_count += 1
                        logger.info(f"Created Connector {cid_out}: Z{zone.zone_id} -> Node {cand_node.node_id} (Dist: {dist:.1f}m)")
                    else:
                        logger.debug(f"Connector Z{zone.zone_id}->N{cand_node.node_id} already exists.")

                    # Connector In: Network -> Centroid
                    cid_in = self.CONNECTOR_ID_OFFSET + (zone.zone_id * 100) + base_idx + 0
                    
                    if (cand_node.id, centroid_pk) not in existing_links:
                        new_link_in = NetworkLink(
                            project_id=project_id,
                            link_id=cid_in,
                            name=f"Conn N{cand_node.node_id}->Z{zone.zone_id}",
                            link_type=link_type,
                            source_node_id=cand_node.id,
                            target_node_id=centroid_pk,
                            length=dist / 1000.0,
                            free_flow_speed=connector_speed_kmh,
                            capacity=connector_capacity,
                            lanes=1
                        )
                        uow.network_links.add(new_link_in)
                        existing_links[(cand_node.id, centroid_pk)] = new_link_in
                        created_count += 1
                        logger.info(f"Created Connector {cid_in}: Node {cand_node.node_id} -> Z{zone.zone_id}")
                    
                    connections_made += 1
                
                if connections_made > 0:
                    connected_centroids += 1
                else:
                    logger.error(f"Failed to connect Zone {zone.zone_id} to any nodes within {max_distance_m}m!")

            uow.commit()
            logger.info(f"Connector Generation Complete. Created: {created_count}. Connected Centroids: {connected_centroids}/{total_centroids}")
            
            if connected_centroids < total_centroids:
                logger.warning(f"CRITICAL: {total_centroids - connected_centroids} centroids remain disconnected!")
            
        return created_count

    def _find_nearest_nodes(self, source: NetworkNode, candidates: List[NetworkNode], k: int = 2) -> List[Tuple[NetworkNode, float]]:
        """
        Find k nearest nodes using Euclidean distance.
        Returns sorted list of (node, distance_meters).
        """
        node_dists = []
        
        sx = source.x or 0.0
        sy = source.y or 0.0
        
        for node in candidates:
            nx = node.x or 0.0
            ny = node.y or 0.0
            
            # Euclidean Distance (assuming cartesian - if lat/lon need haversine, but we stick to simple dist for now)
            # Assuming coordinates are meters or consistent units?
            # If lat/lon, this is wrong. But typical transportation models use UTM (meters).
            # Assuming meters.
            dx = nx - sx
            dy = ny - sy
            dist = math.sqrt(dx*dx + dy*dy)
            
            node_dists.append((node, dist))
            
        # Sort by distance
        node_dists.sort(key=lambda x: x[1])
        
        return node_dists[:k]
