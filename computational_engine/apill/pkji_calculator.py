"""
APILL Module - PKJI 2023 Calculator
Implements Indonesian Road Capacity Guidelines (PKJI 2023) formulas.

CRITICAL: All formulas must match PKJI 2023 exactly for validation.
Reference: Pedoman Kapasitas Jalan Indonesia 2023, Chapter on Signalized Intersections.
"""
import math
from typing import Dict, List, Optional
from dataclasses import dataclass

from od_matrix_app.database.apill.intersection_models import Intersection, Approach
from od_matrix_app.database.apill.traffic_models import VolumeSnapshot, TurningMovement
from od_matrix_app.database.apill.signal_models import SignalPhase


@dataclass
class ApproachCalculation:
    """Results of capacity calculation for one approach"""
    approach_direction: str
    
    # Demand
    demand_pce: float  # pcu/hour
    
    # Saturation Flow Components
    base_saturation_flow: float  # S0 = 600 × We
    adjustment_city_size: float  # F_CS
    adjustment_side_friction: float  # F_SF
    adjustment_gradient: float  # F_G
    adjustment_parking: float  # F_P
    adjustment_right_turn: float  # F_RT
    adjustment_left_turn: float  # F_LT
    adjusted_saturation_flow: float  # S = S0 × F_CS × F_SF × ...
    
    # Capacity
    effective_green: float  # seconds
    green_ratio: float  # g/c
    capacity: float  # C = S × (g/c)
    
    # Performance
    degree_saturation: float  # DS = Q/C
    delay: float  # seconds per vehicle
    queue_avg: float  # average queue (vehicles)
    queue_95: float  # 95th percentile queue (vehicles)
    los: str  # A, B, C, D, E, F


class PKJICalculator:
    """
    Implements PKJI 2023 calculation methodology for signalized intersections.
    
    This class contains pure calculation logic with no database dependencies.
    All methods are stateless and deterministic (same input → same output).
    """
    
    # ===== ADJUSTMENT FACTOR TABLES (PKJI 2023) =====
    
    # City Size Adjustment Factor (F_CS)
    CITY_SIZE_FACTORS = {
        'VeryLarge': 0.94,  # > 3 million population
        'Large': 1.00,      # 1-3 million
        'Medium': 1.03,     # 0.5-1 million
        'Small': 1.06       # < 0.5 million
    }
    
    # Side Friction Adjustment Factor (F_SF)
    SIDE_FRICTION_FACTORS = {
        'VeryLow': 1.00,
        'Low': 0.95,
        'Medium': 0.90,
        'High': 0.85,
        'VeryHigh': 0.84
    }
    
    # Level of Service (LOS) Thresholds - based on delay
    LOS_THRESHOLDS = [
        (10, 'A'),   # delay < 10s
        (20, 'B'),   # 10-20s
        (35, 'C'),   # 20-35s
        (55, 'D'),   # 35-55s
        (80, 'E'),   # 55-80s
        (float('inf'), 'F')  # >= 80s
    ]
    
    # Lost Times (seconds)
    DEFAULT_STARTUP_LOST_TIME = 2.0
    DEFAULT_CLEARANCE_LOST_TIME = 1.0
    
    def __init__(self):
        """Initialize calculator (stateless, no instance variables needed)"""
        pass
    
    # ===== SATURATION FLOW CALCULATION =====
    
    def calculate_base_saturation_flow(self, effective_width: float) -> float:
        """
        Calculate base saturation flow per PKJI 2023.
        
        Formula: S0 = 600 × We
        
        Args:
            effective_width: Effective width of approach (meters)
        
        Returns:
            Base saturation flow (pcu/hour of green time)
        
        Reference: PKJI 2023, Section X.X.X
        """
        if effective_width <= 0:
            raise ValueError(f"Effective width must be positive, got {effective_width}")
        
        S0 = 600 * effective_width
        return S0
    
    def get_city_size_adjustment(self, city_size: str) -> float:
        """
        Get city size adjustment factor (F_CS).
        
        Args:
            city_size: VeryLarge, Large, Medium, or Small
        
        Returns:
            Adjustment factor (0.94-1.06)
        """
        if city_size not in self.CITY_SIZE_FACTORS:
            raise ValueError(f"Invalid city size: {city_size}. Must be one of {list(self.CITY_SIZE_FACTORS.keys())}")
        
        return self.CITY_SIZE_FACTORS[city_size]
    
    def get_side_friction_adjustment(self, side_friction: str) -> float:
        """
        Get side friction adjustment factor (F_SF).
        
        Args:
            side_friction: VeryLow, Low, Medium, High, or VeryHigh
        
        Returns:
            Adjustment factor (0.84-1.00)
        """
        if side_friction not in self.SIDE_FRICTION_FACTORS:
            raise ValueError(f"Invalid side friction: {side_friction}")
        
        return self.SIDE_FRICTION_FACTORS[side_friction]
    
    def calculate_gradient_adjustment(self, gradient_percent: float) -> float:
        """
        Calculate gradient adjustment factor (F_G).
        
        Formula: F_G = 1 + 0.01 × G
        where G is gradient in percent (positive for upslope, negative for downslope)
        
        Args:
            gradient_percent: Gradient in percent (-10 to +10 typical range)
        
        Returns:
            Adjustment factor
        
        Example:
            - Flat (0%): F_G = 1.00
            - Upslope 3%: F_G = 1.03
            - Downslope -2%: F_G = 0.98
        """
        if abs(gradient_percent) > 10:
            raise ValueError(f"Gradient {gradient_percent}% is outside typical range (-10% to +10%)")
        
        F_G = 1.0 + (0.01 * gradient_percent)
        return F_G
    
    def calculate_parking_adjustment(self, has_parking: bool) -> float:
        """
        Calculate parking adjustment factor (F_P).
        
        Formula: F_P = 0.90 if parking exists, 1.00 otherwise
        
        Args:
            has_parking: True if on-street parking present
        
        Returns:
            Adjustment factor (0.90 or 1.00)
        """
        return 0.90 if has_parking else 1.00
    
    def calculate_right_turn_adjustment(self, proportion_right_turn: float) -> float:
        """
        Calculate right-turn adjustment factor (F_RT).
        
        Formula: F_RT = 1.00 - 0.16 × P_RT
        where P_RT is proportion of right-turning vehicles
        
        Args:
            proportion_right_turn: Proportion of right turns (0.0-1.0)
        
        Returns:
            Adjustment factor
        
        Example:
            - No right turns (P_RT=0): F_RT = 1.00
            - 20% right turns (P_RT=0.2): F_RT = 0.968
            - 50% right turns (P_RT=0.5): F_RT = 0.92
        """
        if not 0 <= proportion_right_turn <= 1:
            raise ValueError(f"Right turn proportion must be 0-1, got {proportion_right_turn}")
        
        F_RT = 1.00 - (0.16 * proportion_right_turn)
        return F_RT
    
    def calculate_left_turn_adjustment(self, 
                                      proportion_left_turn: float,
                                      opposing_flow: float,
                                      has_protected_phase: bool) -> float:
        """
        Calculate left-turn adjustment factor (F_LT).
        
        Formula depends on opposing flow and phase type:
        - Protected phase: F_LT = 1.00
        - Permitted phase with low opposing flow (<1000 pcu/hr): F_LT = 0.95
        - Permitted phase with high opposing flow (>=1000 pcu/hr): F_LT = 0.85
        
        Args:
            proportion_left_turn: Proportion of left turns (0.0-1.0)
            opposing_flow: Opposing through traffic (pcu/hour)
            has_protected_phase: True if left turn has protected phase
        
        Returns:
            Adjustment factor (0.85-1.00)
        """
        if not 0 <= proportion_left_turn <= 1:
            raise ValueError(f"Left turn proportion must be 0-1, got {proportion_left_turn}")
        
        if proportion_left_turn == 0:
            return 1.00  # No left turns, no adjustment
        
        if has_protected_phase:
            return 1.00  # Protected phase, no penalty
        
        # Permitted left turn - depends on opposing flow
        if opposing_flow < 1000:
            return 0.95  # Low conflict
        else:
            return 0.85  # High conflict
    
    def calculate_adjusted_saturation_flow(self,
                                          base_saturation_flow: float,
                                          city_size_factor: float,
                                          side_friction_factor: float,
                                          gradient_factor: float,
                                          parking_factor: float,
                                          right_turn_factor: float,
                                          left_turn_factor: float) -> float:
        """
        Calculate adjusted saturation flow.
        
        Formula: S = S0 × F_CS × F_SF × F_G × F_P × F_RT × F_LT
        
        Args:
            base_saturation_flow: S0 = 600 × We
            city_size_factor: F_CS
            side_friction_factor: F_SF
            gradient_factor: F_G
            parking_factor: F_P
            right_turn_factor: F_RT
            left_turn_factor: F_LT
        
        Returns:
            Adjusted saturation flow (pcu/hour of green time)
        """
        S = (base_saturation_flow * 
             city_size_factor * 
             side_friction_factor * 
             gradient_factor * 
             parking_factor * 
             right_turn_factor * 
             left_turn_factor)
        
        return S
    
    # ===== CAPACITY CALCULATION =====
    
    def calculate_effective_green(self, 
                                 green_time: float,
                                 startup_lost_time: float = DEFAULT_STARTUP_LOST_TIME) -> float:
        """
        Calculate effective green time.
        
        Formula: g_eff = g - L_start
        
        Args:
            green_time: Displayed green time (seconds)
            startup_lost_time: Lost time at start of green (typically 2s)
        
        Returns:
            Effective green time (seconds)
        """
        if green_time < startup_lost_time:
            raise ValueError(f"Green time ({green_time}s) must be >= startup lost time ({startup_lost_time}s)")
        
        g_eff = green_time - startup_lost_time
        return g_eff
    
    def calculate_capacity(self,
                          adjusted_saturation_flow: float,
                          effective_green: float,
                          cycle_time: float) -> float:
        """
        Calculate approach capacity.
        
        Formula: C = S × (g/c)
        
        Args:
            adjusted_saturation_flow: S (pcu/hour of green)
            effective_green: g_eff (seconds)
            cycle_time: c (seconds)
        
        Returns:
            Capacity (pcu/hour)
        """
        if cycle_time <= 0:
            raise ValueError(f"Cycle time must be positive, got {cycle_time}")
        
        if effective_green > cycle_time:
            raise ValueError(f"Effective green ({effective_green}s) cannot exceed cycle time ({cycle_time}s)")
        
        green_ratio = effective_green / cycle_time
        capacity = adjusted_saturation_flow * green_ratio
        
        return capacity
    
    def calculate_degree_saturation(self, demand: float, capacity: float) -> float:
        """
        Calculate degree of saturation (DS).
        
        Formula: DS = Q / C
        
        Args:
            demand: Traffic demand (pcu/hour)
            capacity: Approach capacity (pcu/hour)
        
        Returns:
            Degree of saturation (0.0-999.0)
            Returns 999.0 if capacity is zero (invalid configuration)
        """
        if capacity <= 0:
            # Actually, if capacity is 0 and demand is 0, DS is undefined or 0.
            # But usually implies error if demand > 0.
            # If demand is 0 and capacity is 0, we can say 0.
            if demand == 0:
                return 0.0
            return 999.0  # Indicates invalid/oversaturated condition
        
        DS = demand / capacity
        return DS

    # ===== DELAY CALCULATION (Webster's Formula for PKJI) =====
    
    def calculate_delay(self,
                       cycle_time: float,
                       green_ratio: float,
                       degree_saturation: float,
                       demand: float) -> float:
        """
        Calculate average delay per vehicle using Webster's formula adapted for PKJI 2023.
        
        Webster's Full Formula:
        d = [c(1-λ)²] / [2(1-λy)] + [x²] / [2Q(1-x)] - 0.65(c/Q²)^(1/3) × x^(2+5λ)
        
        Where:
        - c = cycle time (seconds)
        - λ = green ratio (g/c)
        - y = flow ratio (Q/S)
        - x = degree of saturation (DS = Q/C)
        - Q = demand flow (pcu/hour)
        
        PKJI 2023 Simplified Implementation:
        For practical applications, PKJI uses simplified version that's more stable:
        
        d ≈ [0.9 × c × (1-λ)²] / [2(1-λ × DS)] + [DS²] / [2Q(1-DS)]
        
        Args:
            cycle_time: Signal cycle time (seconds)
            green_ratio: Ratio of effective green to cycle time (g/c)
            degree_saturation: DS = Q/C
            demand: Traffic demand (pcu/hour)
        
        Returns:
            Average delay per vehicle (seconds)
        
        Special Cases:
        - DS >= 1.0 (oversaturated): Return very high delay (300s) as indicator
        - DS < 0.1 (very low demand): Return uniform delay component only
        
        Reference: PKJI 2023, Section X.X.X; Webster (1958) original paper
        """
        # Input validation
        if cycle_time <= 0:
            raise ValueError(f"Cycle time must be positive, got {cycle_time}")
        if not 0 <= green_ratio <= 1:
            raise ValueError(f"Green ratio must be 0-1, got {green_ratio}")
        if demand < 0:
            raise ValueError(f"Demand cannot be negative, got {demand}")
        
        # Special case: Oversaturated (DS >= 1.0)
        if degree_saturation >= 1.0:
            # Oversaturated condition - delay grows unbounded
            # Return high sentinel value (300s) to indicate problem
            return 300.0
        
        # Special case: Very low demand (DS < 0.1)
        if degree_saturation < 0.1:
            # At very low demand, random delay dominates
            # Uniform delay component only: d = c(1-λ)² / [2(1-λ×DS)]
            d_uniform = (cycle_time * (1 - green_ratio)**2) / (2 * (1 - green_ratio * degree_saturation))
            return d_uniform
        
        # Normal case: 0.1 <= DS < 1.0
        
        # Component 1: Uniform delay (coordination delay)
        # d1 = 0.9 × c × (1-λ)² / [2(1-λ×DS)]
        numerator_1 = 0.9 * cycle_time * (1 - green_ratio)**2
        denominator_1 = 2 * (1 - green_ratio * degree_saturation)
        
        # Prevent division by zero (should not occur if DS < 1.0, but safety check)
        if abs(denominator_1) < 0.001:
            d1 = cycle_time  # Fallback to cycle time as rough estimate
        else:
            d1 = numerator_1 / denominator_1
        
        # Component 2: Random (overflow) delay
        # d2 = DS² / [2Q(1-DS)]
        if demand > 0:
            numerator_2 = degree_saturation**2
            denominator_2 = (2 * demand / 3600) * (1 - degree_saturation)  # Convert demand to veh/second
            
            # Prevent division by zero
            if abs(denominator_2) < 0.00001:
                d2 = 0
            else:
                d2 = numerator_2 / denominator_2
        else:
            d2 = 0
        
        # Total delay
        delay = d1 + d2
        
        # Sanity check: Cap at reasonable maximum (e.g., 200 seconds)
        # If calculation produces unrealistic delay, something is wrong
        if delay > 200:
            delay = 200.0  # Cap at 200s for numerical stability
        
        return delay
    
    # ===== QUEUE LENGTH CALCULATION =====
    
    def calculate_queue_length(self,
                               degree_saturation: float,
                               capacity: float,
                               cycle_time: float) -> tuple[float, float]:
        """
        Calculate average and 95th percentile queue length.
        
        Formulas (PKJI 2023):
        1. Average queue: NQ_avg = [DS²] / [2(1-DS)] × [C/3600]
        2. 95th percentile: NQ_95 = NQ_avg + 2.67 × √(NQ_avg)
        
        The 2.67 factor corresponds to 95th percentile of normal distribution.
        
        Args:
            degree_saturation: DS = Q/C
            capacity: Approach capacity (pcu/hour)
            cycle_time: Signal cycle time (seconds)
        
        Returns:
            Tuple of (average_queue, percentile_95_queue) in vehicles
        
        Special Cases:
        - DS >= 1.0: Return (999, 999) as error indicator
        - DS < 0.1: Return (0, 0) - negligible queuing
        
        Reference: PKJI 2023, Section X.X.X; Akçelik (1980) queue model
        """
        # Special case: Oversaturated
        if degree_saturation >= 1.0:
            return (999.0, 999.0)  # Error indicator
        
        # Special case: Very low demand
        if degree_saturation < 0.1:
            return (0.0, 0.0)  # Negligible queue
        
        # Normal case: Calculate average queue
        numerator = degree_saturation**2
        denominator = 2 * (1 - degree_saturation)
        
        if abs(denominator) < 0.001:
            # Near saturation - queue grows large
            NQ_avg = capacity / 3600 * cycle_time  # Approximate using capacity per cycle
        else:
            NQ_avg = (numerator / denominator) * (capacity / 3600)
        
        # Calculate 95th percentile queue
        # NQ_95 = NQ_avg + 2.67 × √(NQ_avg)
        if NQ_avg > 0:
            NQ_95 = NQ_avg + 2.67 * math.sqrt(NQ_avg)
        else:
            NQ_95 = 0.0
        
        # Sanity check: Queue cannot be negative
        NQ_avg = max(0, NQ_avg)
        NQ_95 = max(0, NQ_95)
        
        return (NQ_avg, NQ_95)
    
    # ===== LEVEL OF SERVICE (LOS) =====
    
    def determine_los(self, delay: float) -> str:
        """
        Determine Level of Service (LOS) based on delay.
        
        LOS Thresholds (PKJI 2023):
        - LOS A: delay < 10 seconds
        - LOS B: 10 ≤ delay < 20 seconds
        - LOS C: 20 ≤ delay < 35 seconds
        - LOS D: 35 ≤ delay < 55 seconds
        - LOS E: 55 ≤ delay < 80 seconds
        - LOS F: delay ≥ 80 seconds
        
        Args:
            delay: Average delay per vehicle (seconds)
        
        Returns:
            LOS letter grade ('A', 'B', 'C', 'D', 'E', or 'F')
        
        Reference: PKJI 2023, Table X.X
        """
        if delay < 0:
            raise ValueError(f"Delay cannot be negative, got {delay}")
        
        for threshold, los in self.LOS_THRESHOLDS:
            if delay < threshold:
                return los
        
        return 'F'  # Fallback (should never reach here due to inf threshold)
    
    # ===== HIGH-LEVEL ANALYSIS METHOD =====
    
    def analyze_approach(self,
                        approach_width_effective: float,
                        city_size: str,
                        side_friction: str,
                        gradient: float,
                        has_parking: bool,
                        proportion_right_turn: float,
                        proportion_left_turn: float,
                        opposing_flow: float,
                        has_protected_left: bool,
                        demand: float,
                        green_time: float,
                        cycle_time: float) -> ApproachCalculation:
        """
        Complete analysis for one approach using PKJI 2023 methodology.
        
        This is the main entry point that orchestrates all calculation steps:
        1. Calculate base saturation flow
        2. Apply adjustment factors
        3. Calculate capacity
        4. Calculate degree of saturation
        5. Calculate delay
        6. Calculate queue lengths
        7. Determine LOS
        
        Args:
            approach_width_effective: Effective approach width (m)
            city_size: 'VeryLarge', 'Large', 'Medium', 'Small'
            side_friction: 'VeryLow', 'Low', 'Medium', 'High', 'VeryHigh'
            gradient: Gradient in percent (positive = upslope)
            has_parking: True if on-street parking present
            proportion_right_turn: Proportion of right turns (0-1)
            proportion_left_turn: Proportion of left turns (0-1)
            opposing_flow: Opposing traffic volume (pcu/hr)
            has_protected_left: True if protected left-turn phase exists
            demand: Traffic demand (pcu/hr)
            green_time: Green time for this approach (seconds)
            cycle_time: Total cycle time (seconds)
        
        Returns:
            ApproachCalculation dataclass with all computed metrics
        """
        # Step 1: Base saturation flow
        S0 = self.calculate_base_saturation_flow(approach_width_effective)
        
        # Step 2: Adjustment factors
        F_CS = self.get_city_size_adjustment(city_size)
        F_SF = self.get_side_friction_adjustment(side_friction)
        F_G = self.calculate_gradient_adjustment(gradient)
        F_P = self.calculate_parking_adjustment(has_parking)
        F_RT = self.calculate_right_turn_adjustment(proportion_right_turn)
        F_LT = self.calculate_left_turn_adjustment(
            proportion_left_turn,
            opposing_flow,
            has_protected_left
        )
        
        # Step 3: Adjusted saturation flow
        S = self.calculate_adjusted_saturation_flow(S0, F_CS, F_SF, F_G, F_P, F_RT, F_LT)
        
        # Step 4: Effective green and capacity
        g_eff = self.calculate_effective_green(green_time)
        C = self.calculate_capacity(S, g_eff, cycle_time)
        
        # Step 5: Degree of saturation
        DS = self.calculate_degree_saturation(demand, C)
        
        # Step 6: Delay
        green_ratio = g_eff / cycle_time
        delay = self.calculate_delay(cycle_time, green_ratio, DS, demand)
        
        # Step 7: Queue lengths
        queue_avg, queue_95 = self.calculate_queue_length(DS, C, cycle_time)
        
        # Step 8: Level of Service
        los = self.determine_los(delay)
        
        # Package results
        result = ApproachCalculation(
            approach_direction="",  # Filled by caller
            demand_pce=demand,
            base_saturation_flow=S0,
            adjustment_city_size=F_CS,
            adjustment_side_friction=F_SF,
            adjustment_gradient=F_G,
            adjustment_parking=F_P,
            adjustment_right_turn=F_RT,
            adjustment_left_turn=F_LT,
            adjusted_saturation_flow=S,
            effective_green=g_eff,
            green_ratio=green_ratio,
            capacity=C,
            degree_saturation=DS,
            delay=delay,
            queue_avg=queue_avg,
            queue_95=queue_95,
            los=los
        )
        
        return result
