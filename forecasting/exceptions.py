from typing import List, Optional

class ForecastingError(Exception):
    """Base exception for all forecasting errors."""
    pass

class InvalidScenarioError(ForecastingError):
    """
    Scenario configuration invalid (e.g. missing beta, invalid method).
    
    Attributes:
        scenario_id: ID of invalid scenario
        validation_errors: List of specific validation failures
    """
    def __init__(self, scenario_id: int, validation_errors: List[str]):
        self.scenario_id = scenario_id
        self.validation_errors = validation_errors
        super().__init__(
            f"Scenario {scenario_id} invalid:\n" + 
            "\n".join(f"  - {err}" for err in validation_errors)
        )

class MissingDataError(ForecastingError):
    """
    Required input data not found (matrix, factors, etc).
    
    Attributes:
        missing_type: Type of missing data ('matrix', 'factors', etc)
        referenced_id: ID of missing resource
    """
    def __init__(self, missing_type: str, referenced_id: int):
        self.missing_type = missing_type
        self.referenced_id = referenced_id
        super().__init__(
            f"Missing {missing_type} with ID {referenced_id}"
        )

class EngineExecutionError(ForecastingError):
    """
    Algorithm failed to converge or crashed during execution.
    
    Attributes:
        method: Forecasting method used ('furness' | 'dcgr')
        reason: Description of failure
    """
    def __init__(self, method: str, reason: str):
        self.method = method
        self.reason = reason
        super().__init__(
            f"Forecasting engine '{method}' failed: {reason}"
        )

class PersistenceError(ForecastingError):
    """
    Database commit or write operation failed.
    
    Attributes:
        operation: Description of failed operation
        original_error: The underlying database exception
    """
    def __init__(self, operation: str, original_error: Exception):
        self.operation = operation
        self.original_error = original_error
        super().__init__(
            f"Database failure during '{operation}': {str(original_error)}"
        )
