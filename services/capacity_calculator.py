"""
PKJI 2023 Capacity Calculator Service.
Implements the capacity formula: C = C0 * FCLJ * FCPA * FCHS * FCUK
"""
from od_matrix_app.utils.pkji_2023_reference import (
    get_base_capacity, get_width_factor, get_city_size_factor, 
    get_side_friction_factor, FCPA
)

class CapacityCalculator:
    """Service to calculate road capacity based on PKJI 2023."""
    
    @staticmethod
    def calculate_capacity(
        road_type: str,     # '4/2-T', '6/2-T', '2/2-TT', 'One-Way'
        lanes: int,
        width: float,       # Total width for 2/2-TT, Per-lane width for others
        friction_class: str, # 'SR', 'R', 'S', 'T', 'ST'
        city_size_pop: float, # Population in millions
        split_major: int = 50, # Directional split (50, 55, 60, etc.) for 2/2-TT
        has_kerb: bool = True  # Whether road has kerb or shoulder
    ) -> float:
        """
        Calculate capacity (C) in smp/jam.
        
        Args:
            road_type: Type of road
            lanes: Number of lanes (total or per direction? PKJI C0 is usually per lane for divided)
                   For 2/2-TT, C0=2800 total.
                   For divided, C0=1700 per lane per direction.
            width: Lane width (LLE) or Total width (LJE) depending on type
            friction_class: Side friction class
            city_size_pop: City population in millions
            split_major: Directional split (e.g. 60 for 60/40)
            has_kerb: True for Kerb, False for Shoulder
            
        Returns:
            Calculated capacity (smp/jam)
        """
        # 1. Base Capacity (C0)
        c0 = get_base_capacity(road_type)
        
        # 2. Width Factor (FCLJ)
        fclj = get_width_factor(road_type, width)
        
        # 3. Directional Split (FCPA)
        fcpa = 1.0
        if road_type == '2/2-TT':
            # Map nearest split
            if split_major >= 68: s=70
            elif split_major >= 63: s=65
            elif split_major >= 58: s=60
            elif split_major >= 53: s=55
            else: s=50
            fcpa = FCPA.get(s, 1.0)
            
        # 4. Side Friction (FCHS)
        fchs = get_side_friction_factor(road_type, friction_class, width if not has_kerb else 1.0, has_kerb)
        # Note: width passed to fchs depends on Shoulder width or Kerb distance.
        # This generic calculator assumes default geometry if precise shoulder width not known.
        # But wait, 'width' arg here is ROAD width. FCHS needs SHOULDER width.
        # If we don't have shoulder width, we might need a default or another arg.
        # For this implementation, we'll assume standard shoulder/kerb distance (e.g. 1.0m) if not provided.
        # Or better, accept separate args.
        # Given the Excel template only asks for Width (Road Width), we might have to assume default shoulder width.
        # PKJI usually assumes some standards. Let's use 1.0m shoulder/kerb distance as conservative default.
        fchs = get_side_friction_factor(road_type, friction_class, width=1.0, has_kerb=has_kerb)
        
        # 5. City Size (FCUK)
        fcuk = get_city_size_factor(city_size_pop)
        
        # Calculate
        capacity = c0 * fclj * fcpa * fchs * fcuk
        
        # Adjust for number of lanes for divided roads
        # C0 for 4/2-T is "Per Lane". So for the link (usually representing one direction or full road?)
        # od_matrix_app usually models links as *directional*.
        # So providing 'lanes' (e.g. 2 for 4/2-D one way) calculates total.
        if road_type != '2/2-TT':
            capacity *= lanes

        return round(capacity, 2)
