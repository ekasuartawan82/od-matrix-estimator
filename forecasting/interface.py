from abc import ABC, abstractmethod
from typing import Tuple, Any
import numpy as np

from od_matrix_app.forecasting.types import EngineStats

class ForecastingEngine(ABC):
    """
    Abstract Base Class for all forecasting algorithms.
    Ensures uniform interface for the Service layer.
    """
    
    @abstractmethod
    def run(
        self, 
        base_matrix: np.ndarray, 
        target_productions: np.ndarray, 
        target_attractions: np.ndarray,
        **kwargs
    ) -> Tuple[np.ndarray, EngineStats]:
        """
        Execute forecasting algorithm.
        
        Args:
            base_matrix: Base year OD matrix (balanced).
            target_productions: Future year production targets (P).
            target_attractions: Future year attraction targets (A).
            **kwargs: Algorithm-specific parameters (epsilon, tolerance, etc).
            
        Returns:
            (result_matrix, stats_object)
        """
        pass
