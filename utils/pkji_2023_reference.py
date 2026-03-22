"""
PKJI 2023 Reference Tables
Based on Pedoman Kapasitas Jalan Indonesia 2023 (Chapter 4: Urban Roads)
"""
from typing import Dict, Tuple, Optional

# Table 4-1: Base Capacity (C0)
# (Road Type) -> Base Capacity (smp/jam)
BASE_CAPACITY: Dict[str, int] = {
    '4/2-T': 1700,  # Per lane
    '6/2-T': 1700,  # Per lane
    '8/2-T': 1700,  # Per lane
    'One-Way': 1700, # Per lane (1/1, 2/1, 3/1)
    '2/2-TT': 2800  # Total both directions
}

# Table 4-3: Width Adjustment (FCLJ)
# (Road Type, Effective Lane Width) -> FCLJ
# Note: For 2/2-TT, width is total width (LJE_2_arah). For others, it's per lane width (LLE).
# Interpolation logic might be needed, but for lookup we define key points.
FCLJ_DIVIDED: Dict[float, float] = {
    3.00: 0.92,
    3.25: 0.96,
    3.50: 1.00,
    3.75: 1.04,
    4.00: 1.08
}

FCLJ_UNDIVIDED: Dict[float, float] = {
    5.00: 0.56,
    6.00: 0.87,
    7.00: 1.00,
    8.00: 1.14,
    9.00: 1.25,
    10.00: 1.29,
    11.00: 1.34
}

# Table 4-4: Directional Split Adjustment (FCPA) - Only for 2/2-TT
# (Split %) -> FCPA
# Key is the major split percentage (e.g., 50 means 50-50, 70 means 70-30)
FCPA: Dict[int, float] = {
    50: 1.00,
    55: 0.97,
    60: 0.94,
    65: 0.91,
    70: 0.88
}

# Table 4-7: City Size Adjustment (FCUK)
# (City Size Category) -> FCUK
# Format: (Min_Pop_Million, Max_Pop_Million, FCUK)
CITY_SIZE_FACTORS = [
    (0.0, 0.1, 0.86),   # Sangat Kecil
    (0.1, 0.5, 0.90),   # Kecil
    (0.5, 1.0, 0.94),   # Sedang
    (1.0, 3.0, 1.00),   # Besar
    (3.0, 99.9, 1.04)   # Sangat Besar
]

CITY_SIZE_MAP: Dict[str, float] = {
    "Sangat Kecil (<0.1m)": 0.86,
    "Kecil (0.1-0.5m)": 0.90,
    "Sedang (0.5-1.0m)": 0.94,
    "Besar (1.0-3.0m)": 1.00,
    "Sangat Besar (>3.0m)": 1.04
}

# Friction Class Codes
FRICTION_CLASSES = ['SR', 'R', 'S', 'T', 'ST']
FRICTION_CLASS_NAMES = {
    'SR': 'Sangat Rendah',
    'R': 'Rendah',
    'S': 'Sedang',
    'T': 'Tinggi',
    'ST': 'Sangat Tinggi'
}

# Table 4-5: Side Friction (FCHS) - Roads with Shoulders (2/2-TT or One Way)
# (Friction Class) -> {Shoulder Width -> FCHS}
# Keys: shoulder width bins [<=0.5, 1.0, 1.5, >=2.0]
# Simplified lookup: mapped by closest width
FCHS_SHOULDER_22TT: Dict[str, Dict[float, float]] = {
    'SR': {0.5: 0.94, 1.0: 0.96, 1.5: 0.99, 2.0: 1.01},
    'R':  {0.5: 0.92, 1.0: 0.94, 1.5: 0.97, 2.0: 1.00},
    'S':  {0.5: 0.89, 1.0: 0.92, 1.5: 0.95, 2.0: 0.98},
    'T':  {0.5: 0.82, 1.0: 0.86, 1.5: 0.90, 2.0: 0.95},
    'ST': {0.5: 0.73, 1.0: 0.79, 1.5: 0.85, 2.0: 0.91}
}

FCHS_SHOULDER_42T: Dict[str, Dict[float, float]] = {
    'SR': {0.5: 0.96, 1.0: 0.98, 1.5: 1.01, 2.0: 1.03},
    'R':  {0.5: 0.94, 1.0: 0.97, 1.5: 1.00, 2.0: 1.02},
    'S':  {0.5: 0.92, 1.0: 0.95, 1.5: 0.98, 2.0: 1.00},
    'T':  {0.5: 0.88, 1.0: 0.92, 1.5: 0.95, 2.0: 0.98},
    'ST': {0.5: 0.84, 1.0: 0.88, 1.5: 0.92, 2.0: 0.96}
}

# Table 4-6: Side Friction (FCHS) - Roads with Kerbs (Berkereb)
# (Friction Class) -> {Distance Kerb-Obstacle -> FCHS}
# Keys: distance bins [<=0.5, 1.0, 1.5, >=2.0]
FCHS_KERB_22TT: Dict[str, Dict[float, float]] = {
    'SR': {0.5: 0.93, 1.0: 0.95, 1.5: 0.97, 2.0: 0.99},
    'R':  {0.5: 0.90, 1.0: 0.92, 1.5: 0.95, 2.0: 0.97},
    'S':  {0.5: 0.86, 1.0: 0.88, 1.5: 0.91, 2.0: 0.94},
    'T':  {0.5: 0.78, 1.0: 0.81, 1.5: 0.84, 2.0: 0.88},
    'ST': {0.5: 0.68, 1.0: 0.72, 1.5: 0.77, 2.0: 0.82}
}

FCHS_KERB_42T: Dict[str, Dict[float, float]] = {
    'SR': {0.5: 0.95, 1.0: 0.97, 1.5: 0.99, 2.0: 1.01},
    'R':  {0.5: 0.94, 1.0: 0.96, 1.5: 0.98, 2.0: 1.00},
    'S':  {0.5: 0.91, 1.0: 0.93, 1.5: 0.95, 2.0: 0.98},
    'T':  {0.5: 0.86, 1.0: 0.89, 1.5: 0.92, 2.0: 0.95},
    'ST': {0.5: 0.81, 1.0: 0.85, 1.5: 0.88, 2.0: 0.92}
}

def get_base_capacity(road_type: str) -> int:
    """Get Base Capacity (C0) from Table 4-1."""
    if road_type == '2/2-TT':
        return 2800
    return 1700 # Per lane for others

def get_width_factor(road_type: str, width: float) -> float:
    """Get Width Adjustment Factor (FCLJ) from Table 4-3."""
    # Logic to interpolate or find nearest bin
    if road_type == '2/2-TT':
        # Use total width (4.0 - 15.0 usually)
        # Bins: 5, 6, 7, 8, 9, 10, 11
        if width <= 5.0: return 0.56
        if width >= 11.0: return 1.34
        # Naive lookup for now, ideally interpolation
        # Let's simple mapping for exact or closest typical values
        width_int = round(width)
        return FCLJ_UNDIVIDED.get(float(width_int), 1.0) 
    else:
        # Per lane width (usually 3.0 - 4.0)
        # If width > 6, assume multiple lanes passed, divide by lanes?
        # No, input should be effective lane width (LLE).
        # Bins: 3.0, 3.25, 3.5, 3.75, 4.0
        if width <= 3.0: return 0.92
        if width >= 4.0: return 1.08
        
        # Closest bin logic
        diffs = {k: abs(width - k) for k in FCLJ_DIVIDED}
        closest = min(diffs, key=diffs.get)
        return FCLJ_DIVIDED[closest]

def get_city_size_factor(pop_million: float) -> float:
    """Get City Size Factor (FCUK) from Table 4-7."""
    for min_p, max_p, factor in CITY_SIZE_FACTORS:
        if min_p <= pop_million < max_p:
            return factor
    return 1.04 # Fallback > 3.0

def get_side_friction_factor(road_type: str, friction_class: str, 
                           width: float, has_kerb: bool = True) -> float:
    """Get Side Friction Factor (FCHS) from Table 4-5/4-6."""
    # Determine which dictionary to use
    if has_kerb:
        table = FCHS_KERB_22TT if road_type == '2/2-TT' or road_type == 'One-Way' else FCHS_KERB_42T
    else:
        table = FCHS_SHOULDER_22TT if road_type == '2/2-TT' or road_type == 'One-Way' else FCHS_SHOULDER_42T
        
    class_data = table.get(friction_class)
    if not class_data:
        return 1.0 # Default
        
    # Find closest width bin (0.5, 1.0, 1.5, 2.0)
    bins = [0.5, 1.0, 1.5, 2.0]
    closest_width = min(bins, key=lambda x: abs(x - width))
    
    return class_data.get(closest_width, 1.0)
