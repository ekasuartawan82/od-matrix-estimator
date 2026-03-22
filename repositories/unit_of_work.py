"""
Unit of Work Pattern Implementation
====================================

Coordinates multiple repository operations into a single atomic transaction.

Usage:
    with UnitOfWork() as uow:
        project = uow.projects.add(new_project)
        matrix = uow.od_matrices.save_from_numpy(...)
        uow.commit()

If any operation fails or exception raised, automatic rollback occurs.
"""

import logging
from typing import Optional
from od_matrix_app.database.base import get_session

logger = logging.getLogger(__name__)
from od_matrix_app.repositories.project_repository import ProjectRepository
from od_matrix_app.repositories.od_matrix_repository import ODMatrixRepository
from od_matrix_app.repositories.validation_repository import ValidationRepository
from od_matrix_app.repositories.calibration_repository import CalibrationRepository
from od_matrix_app.repositories.zone_repository import ZoneRepository
from od_matrix_app.repositories.network_repository import (
    NetworkNodeRepository,
    NetworkLinkRepository,
)
from od_matrix_app.repositories.cost_matrix_repository import CostMatrixRepository
from od_matrix_app.repositories.traffic_count_repository import TrafficCountRepository

from od_matrix_app.repositories.forecast_scenario_repository import ForecastScenarioRepository
from od_matrix_app.repositories.growth_factor_repository import ZoneGrowthFactorRepository
# Keeping others if they are still in forecasting_repositories or needing split?
# User mainly asked for these two. I will assume others can stay or be imported if they were split.
# But wait, I only split 2. The other 2 (Results, Comparisons) are still in forecasting_repositories?
# I'll keep the import for the others from forecasting_repositories if I didn't split them.
from od_matrix_app.repositories.forecasting_repositories import (
    ForecastResultRepository,
    ScenarioComparisonRepository
)


class UnitOfWork:
    """
    Coordinates multiple repository operations in a single transaction.

    Implements context manager protocol for clean resource management.
    All repositories share the same SQLAlchemy session, ensuring atomicity.

    WARNINGS:
    1. Thread Safety: This class is NOT thread-safe. A new instance must be created
       for each thread or request context. Do not share instances across threads.

    2. Post-Commit Access: Objects are expired on commit (expire_on_commit=True).
       Accessing object attributes after the 'with' block will trigger a lazy load.
       If the session is closed, this raises 'DetachedInstanceError'.
       Best Practice: Capture IDs or needed values inside the block.

    3. Error Handling:
       - If an exception occurs, 'rollback()' is attempted automatically.
       - 'close()' is guaranteed to run even if 'rollback()' fails.
       - Exceptions are propagated to the caller (returns False).
    """

    def __init__(self, session_factory=None):
        """
        Initialize Unit of Work.

        Creates a new session that will be shared by all repositories.
        Repositories are lazily instantiated on first access.
        
        Args:
            session_factory: Optional callable that returns a Session.
                            Used for testing (injection).
        """
        if session_factory:
            self.session = session_factory()
        else:
            self.session = get_session()
            
        self._projects = None
        self._od_matrices = None
        self._validations = None
        self._calibrations = None
        self._zones = None
        self._network_nodes = None
        self._network_links = None
        self._cost_matrices = None
        self._traffic_counts = None
        
        self._forecast_scenarios = None
        self._growth_factors = None
        self._forecast_results = None
        self._comparisons = None

    def __enter__(self):
        """
        Enter context manager.
        """
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """
        Exit context manager.
        Handles cleanup and automatic rollback on exceptions.
        """
        try:
            if exc_type is not None:
                logger.debug(f"Rolling back due to {exc_type.__name__}")
                self.session.rollback()
        except Exception as rollback_error:
            # If rollback fails, we log it critically but must proceed to close
            logger.error(f"Rollback failed: {rollback_error}")

        try:
            self.session.close()
        except Exception as close_error:
            # If close fails, we log it critically
            logger.error(f"Close failed: {close_error}")

        return False

    @property
    def projects(self) -> ProjectRepository:
        if self._projects is None:
            self._projects = ProjectRepository(self.session)
        return self._projects

    @property
    def od_matrices(self) -> ODMatrixRepository:
        if self._od_matrices is None:
            self._od_matrices = ODMatrixRepository(self.session)
        return self._od_matrices

    @property
    def validations(self) -> ValidationRepository:
        if self._validations is None:
            self._validations = ValidationRepository(self.session)
        return self._validations

    @property
    def calibrations(self) -> CalibrationRepository:
        if self._calibrations is None:
            self._calibrations = CalibrationRepository(self.session)
        return self._calibrations

    @property
    def zones(self) -> ZoneRepository:
        if self._zones is None:
            self._zones = ZoneRepository(self.session)
        return self._zones

    @property
    def network_nodes(self) -> NetworkNodeRepository:
        if self._network_nodes is None:
            self._network_nodes = NetworkNodeRepository(self.session)
        return self._network_nodes

    @property
    def network_links(self) -> NetworkLinkRepository:
        if self._network_links is None:
            self._network_links = NetworkLinkRepository(self.session)
        return self._network_links

    @property
    def cost_matrices(self) -> CostMatrixRepository:
        if self._cost_matrices is None:
            self._cost_matrices = CostMatrixRepository(self.session)
        return self._cost_matrices

    @property
    def traffic_counts(self) -> TrafficCountRepository:
        if self._traffic_counts is None:
            self._traffic_counts = TrafficCountRepository(self.session)
        return self._traffic_counts

    def commit(self):
        """
        Commit all changes in the current transaction.
        All repository operations since context entered are persisted atomically.
        """
        self.session.commit()

    def rollback(self):
        """
        Explicitly rollback current transaction.
        """
        self.session.rollback()

    def flush(self):
        """
        Flush pending changes to database to generate IDs.
        Does not commit transaction.
        """
        self.session.flush()


    @property
    def forecast_scenarios(self) -> ForecastScenarioRepository:
        if not hasattr(self, "_forecast_scenarios") or self._forecast_scenarios is None:
            self._forecast_scenarios = ForecastScenarioRepository(self.session)
        return self._forecast_scenarios

    @property
    def growth_factors(self) -> ZoneGrowthFactorRepository:
        if not hasattr(self, "_growth_factors") or self._growth_factors is None:
            self._growth_factors = ZoneGrowthFactorRepository(self.session)
        return self._growth_factors

    @property
    def forecast_results(self) -> ForecastResultRepository:
        if not hasattr(self, "_forecast_results") or self._forecast_results is None:
            self._forecast_results = ForecastResultRepository(self.session)
        return self._forecast_results
        
    @property
    def comparisons(self) -> ScenarioComparisonRepository:
        if not hasattr(self, "_comparisons") or self._comparisons is None:
            self._comparisons = ScenarioComparisonRepository(self.session)
        return self._comparisons

