"""
Network Assignment and Graph Implementation (Prototype)
Independent implementation based on reference understanding.
"""

import networkx as nx
import numpy as np
import logging
from dataclasses import dataclass, field
from typing import List, Dict, Tuple, Optional, Set

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class Node:
    id: int
    is_centroid: bool = False
    zone_id: Optional[int] = None
    x: float = 0.0
    y: float = 0.0


@dataclass
class Link:
    id: int
    u: int
    v: int
    cost: float  # Generalized cost (usually time)
    capacity: float = 99999.0 # Added for UE assignment


@dataclass
class AssignmentResult:
    link_volumes: Dict[int, float]
    total_trips: float
    computation_time: float
    cache_hit_rate: float


class TransportationNetwork:
    """Wrapper around NetworkX for Transportation specific tasks."""

    def __init__(self):
        self.graph = nx.DiGraph()
        self.nodes = {}
        self.links = {}
        self.centroid_map = {}  # zone_id -> node_id

    def add_node(self, node: Node):
        if node.id in self.nodes:
            raise ValueError(f"Node {node.id} exists.")

        self.nodes[node.id] = node
        self.graph.add_node(node.id, obj=node)

        if node.is_centroid:
            if node.zone_id is None:
                raise ValueError(f"Centroid node {node.id} must have zone_id")
            self.centroid_map[node.zone_id] = node.id

    def add_link(self, link: Link):
        if link.id in self.links:
            raise ValueError(f"Link {link.id} exists.")

        if link.u not in self.nodes or link.v not in self.nodes:
            raise ValueError(f"Link endpoints {link.u}->{link.v} do not exist.")

        self.links[link.id] = link
        # 'weight' is used by nx.shortest_path. We maps 'cost' to it.
        self.graph.add_edge(link.u, link.v, link_id=link.id, weight=link.cost)

    def get_shortest_path(self, origin_node: int, dest_node: int) -> List[int]:
        """Returns list of LINK IDs forming the shortest path."""
        try:
            # Get path of nodes: [n1, n2, n3...]
            node_path = nx.shortest_path(
                self.graph, origin_node, dest_node, weight="weight"
            )

            # Convert to links
            link_path = []
            for i in range(len(node_path) - 1):
                u, v = node_path[i], node_path[i + 1]
                edge_data = self.graph.get_edge_data(u, v)
                link_path.append(edge_data["link_id"])

            return link_path
        except nx.NetworkXNoPath:
            return []

    def is_connected(self) -> bool:
        """Checks if all centroids are reachable from each other."""
        # Check 1: Graph Strong Connectivity (Fastest but strict)
        if nx.is_strongly_connected(self.graph):
            return True

        # Check 2: Centroid-to-Centroid reachability (Slower but accurate)
        centroids = list(self.centroid_map.values())
        if not centroids:
            return True  # Empty network

        # We can use Floyd-Warshall or BFS from each centroid
        # For simplicity in prototype, we'll assume if graph isn't strongly connected
        # we warn but proceed, or check components.
        # Let's check if all centroids belong to the same strongly connected component
        sccs = list(nx.strongly_connected_components(self.graph))
        # Find which component contains the most centroids
        max_centroids = 0
        total_centroids = len(centroids)

        for scc in sccs:
            count = sum(1 for n in scc if n in centroids)
            if count > max_centroids:
                max_centroids = count

        return max_centroids == total_centroids


class TrafficAssignment:
    """Performs All-or-Nothing Assignment with Caching."""

    def __init__(self, network: TransportationNetwork):
        self.network = network
        self.path_cache = {}  # (o_zone, d_zone) -> [link_ids]
        self.cache_hits = 0
        self.cache_misses = 0

        # Check connectivity on init (Fail fast)
        if not self.network.is_connected():
            logger.warning(
                "Network has disconnected centroids! Assignment may fail for some pairs."
            )

    def run(self, od_matrix: np.ndarray, zone_list: List[int]) -> AssignmentResult:
        import time

        start = time.time()

        self.cache_hits = 0
        self.cache_misses = 0

        # Initialize volume counters
        link_vol = {lid: 0.0 for lid in self.network.links.keys()}
        total_trips = 0.0

        n_zones = len(zone_list)
        if od_matrix.shape != (n_zones, n_zones):
            raise ValueError("OD Matrix shape mismatch with zone list.")

        for i, o_zone in enumerate(zone_list):
            for j, d_zone in enumerate(zone_list):
                vol = od_matrix[i, j]
                if vol <= 1e-9:
                    continue

                if o_zone == d_zone:
                    continue  # Ignore intrazonal for assignment (no network load)

                # Cache Lookup
                key = (o_zone, d_zone)

                if key in self.path_cache:
                    path = self.path_cache[key]
                    self.cache_hits += 1
                else:
                    o_node = self.network.centroid_map.get(o_zone)
                    d_node = self.network.centroid_map.get(d_zone)

                    if o_node is None or d_node is None:
                        logger.warning(f"Zone {o_zone} or {d_zone} has no centroid.")
                        continue

                    path = self.network.get_shortest_path(o_node, d_node)
                    self.path_cache[key] = path
                    self.cache_misses += 1

                # Assign Volume
                for lid in path:
                    link_vol[lid] += vol

                total_trips += vol

        end = time.time()

        total_access = self.cache_hits + self.cache_misses
        rate = (self.cache_hits / total_access) if total_access > 0 else 0

        return AssignmentResult(
            link_volumes=link_vol,
            total_trips=total_trips,
            computation_time=end - start,
            cache_hit_rate=rate,
        )
