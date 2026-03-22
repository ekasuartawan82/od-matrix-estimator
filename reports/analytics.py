
import numpy as np
import pandas as pd
from typing import List, Dict, Any

class MatrixAnalytics:
    """Utilities for analyzing OD matrices for reporting."""
    
    @staticmethod
    def rank_zones_by_production(
        matrix: np.ndarray,
        zone_names: List[str],
        top_n: int = 5
    ) -> List[List[Any]]:
        """
        Rank zones by trip production (row sums).
        Returns list of [Rank, Zone Name, Volume, % Share]
        """
        productions = matrix.sum(axis=1)
        total = productions.sum()
        
        df = pd.DataFrame({
            'Zone': zone_names,
            'Production': productions
        })
        df = df.sort_values('Production', ascending=False)
        df = df.head(top_n)
        
        results = []
        for i, (idx, row) in enumerate(df.iterrows()):
            share = (row['Production'] / total) * 100 if total > 0 else 0
            results.append([
                str(i + 1),
                row['Zone'],
                f"{row['Production']:,.0f}",
                f"{share:.1f}%"
            ])
        return results
    
    @staticmethod
    def rank_zones_by_attraction(
        matrix: np.ndarray,
        zone_names: List[str],
        top_n: int = 5
    ) -> List[List[Any]]:
        """
        Rank zones by trip attraction (col sums).
        Returns list of [Rank, Zone Name, Volume, % Share]
        """
        attractions = matrix.sum(axis=0)
        total = attractions.sum()
        
        df = pd.DataFrame({
            'Zone': zone_names,
            'Attraction': attractions
        })
        df = df.sort_values('Attraction', ascending=False)
        df = df.head(top_n)
        
        results = []
        for i, (idx, row) in enumerate(df.iterrows()):
            share = (row['Attraction'] / total) * 100 if total > 0 else 0
            results.append([
                str(i + 1),
                row['Zone'],
                f"{row['Attraction']:,.0f}",
                f"{share:.1f}%"
            ])
        return results
    
    @staticmethod
    def find_top_od_pairs(
        matrix: np.ndarray,
        zone_names: List[str],
        top_n: int = 10,
        exclude_diagonal: bool = True
    ) -> List[List[Any]]:
        """
        Find top N OD pairs by volume.
        Returns list of [Rank, Origin, Destination, Volume, % Share]
        """
        n = len(zone_names)
        total_trips = matrix.sum()
        pairs = []
        
        for i in range(n):
            for j in range(n):
                if exclude_diagonal and i == j:
                    continue
                
                vol = matrix[i, j]
                if vol > 0:
                    pairs.append({
                        'Origin': zone_names[i],
                        'Destination': zone_names[j],
                        'Volume': vol
                    })
        
        if not pairs:
            return []
            
        df = pd.DataFrame(pairs)
        df = df.sort_values('Volume', ascending=False).head(top_n)
        
        results = []
        for i, (idx, row) in enumerate(df.iterrows()):
            share = (row['Volume'] / total_trips) * 100 if total_trips > 0 else 0
            results.append([
                str(i + 1),
                row['Origin'],
                row['Destination'],
                f"{row['Volume']:,.0f}",
                f"{share:.1f}%"
            ])
            
        return results

    @staticmethod
    def compare_growth(
        base_matrix: np.ndarray,
        forecast_matrix: np.ndarray,
        zone_names: List[str]
    ) -> Dict[str, Any]:
        """
        Calculate aggregate growth metrics.
        """
        base_total = base_matrix.sum()
        forecast_total = forecast_matrix.sum()
        
        diff = forecast_total - base_total
        pct = (diff / base_total * 100) if base_total > 0 else 0
        
        return {
            'base_total': base_total,
            'forecast_total': forecast_total,
            'diff_abs': diff,
            'diff_pct': pct
        }
