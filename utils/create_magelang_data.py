"""
Generate Magelang Dummy Data
============================

Creates Excel files for the Magelang workflow.
"""

import pandas as pd
import numpy as np
from pathlib import Path

DATA_DIR = Path("data/magelang")
DATA_DIR.mkdir(parents=True, exist_ok=True)


def create_zones():
    """Create zones.xlsx"""
    data = {
        "zone_id": [1, 2, 3, 4, 5, 6, 7],
        "name": [
            "Magelang Utara (CBD)",
            "Magelang Selatan (Res)",
            "Magelang Tengah (Com)",
            "Mertoyudan (Ind)",
            "Secang (Res)",
            "Bandongan (Res)",
            "Borobudur (Tour)",
        ],
        "centroid_x": [0, 0, 5, 5, -5, -5, 0],
        "centroid_y": [5, -5, 5, -5, 5, -5, 0],
        "production": [500, 1500, 800, 400, 1200, 1000, 600],
        "attraction": [1800, 600, 1500, 1000, 400, 300, 400],
    }
    # Check balance
    p_sum = sum(data["production"])
    a_sum = sum(data["attraction"])
    print(f"P: {p_sum}, A: {a_sum}")

    df = pd.DataFrame(data)
    df.to_excel(DATA_DIR / "zones.xlsx", index=False)
    print("Created zones.xlsx")


def create_network():
    """Create network.xlsx"""
    # Simple network:
    # Centroids [1-7] connect to a ring road nodes [101-106] and inner nodes [201]

    # Let's keep it simpler: Direct connections via 'intersections'
    # Nodes 11, 12, 13, 14, 15, 16 arranged in a hexagon with 17 in center
    # Centroids 1..7 attach to these.

    links = []
    link_id = 1

    # Define some road segments
    # (from, to, length, speed)
    segments = [
        # Ring road
        (101, 102, 5.0, 40),
        (102, 103, 5.0, 40),
        (103, 104, 5.0, 40),
        (104, 105, 5.0, 40),
        (105, 106, 5.0, 40),
        (106, 101, 5.0, 40),
        # Cross town
        (101, 201, 3.0, 30),
        (104, 201, 3.0, 30),
        (102, 201, 3.0, 30),
        (105, 201, 3.0, 30),
        # Centroid connectors (short, slow)
        (1, 101, 1.0, 20),
        (2, 104, 1.0, 20),
        (3, 102, 1.0, 20),
        (4, 105, 1.0, 20),
        (5, 106, 1.0, 20),
        (6, 103, 1.0, 20),
        (7, 201, 0.5, 20),
    ]

    # Add reverse links automatically
    full_segments = []
    for u, v, dist, speed in segments:
        full_segments.append((u, v, dist, speed))
        full_segments.append((v, u, dist, speed))

    for u, v, dist, speed in full_segments:
        links.append(
            {
                "link_id": link_id,
                "from_node": u,
                "to_node": v,
                "length_km": dist,
                "speed_kph": speed,
            }
        )
        link_id += 1

    df = pd.DataFrame(links)
    df.to_excel(DATA_DIR / "network.xlsx", index=False)
    print("Created network.xlsx")
    return df


def create_counts(network_df):
    """Create traffic_counts.xlsx"""
    # Pick random links to have counts
    # We set 'observed volume' arbitrarily for testing prototype

    links = network_df["link_id"].tolist()
    # Pick every 3rd link
    observed_links = links[::3]

    counts = []
    for lid in observed_links:
        # Generate fake volume
        vol = np.random.randint(100, 1000)
        counts.append({"link_id": lid, "observed_volume": vol})

    df = pd.DataFrame(counts)
    df.to_excel(DATA_DIR / "traffic_counts.xlsx", index=False)
    print("Created traffic_counts.xlsx")


if __name__ == "__main__":
    create_zones()
    net_df = create_network()
    create_counts(net_df)
