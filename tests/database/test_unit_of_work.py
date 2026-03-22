"""
Tests for Unit of Work Pattern
================================

Verifies transactional behavior: atomic commits, rollbacks, error handling.
"""

import pytest
import numpy as np
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, object_session
from od_matrix_app.database.base import Base, db_manager
from od_matrix_app.repositories.unit_of_work import UnitOfWork
from od_matrix_app.database.models import Project, Zone


@pytest.fixture(scope="function")
def db_session():
    """Create in-memory database for testing."""
    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)

    # Override global db_manager engine/session factory for UoW to pick up the test DB
    old_engine = db_manager.engine
    old_session_local = db_manager.SessionLocal

    db_manager.engine = engine
    db_manager.SessionLocal = sessionmaker(
        bind=engine, expire_on_commit=True, autoflush=False
    )

    yield

    # Teardown
    db_manager.engine = old_engine
    db_manager.SessionLocal = old_session_local


def test_commit_success(db_session):
    """
    Test: Successful commit persists all changes.
    """
    # Arrange
    project = Project(name="Test Project", location="Test City", analysis_year=2024)

    # Act
    with UnitOfWork() as uow:
        saved_project = uow.projects.add(project)
        uow.commit()
        # Capture ID before session close/expiry
        project_id = saved_project.id

    # Assert
    with UnitOfWork() as uow:
        retrieved = uow.projects.get_by_id(project_id)
        assert retrieved is not None
        assert retrieved.name == "Test Project"


def test_rollback_on_error(db_session):
    """
    Test: Exception causes automatic rollback.
    """
    # Act - simulate error scenario
    try:
        with UnitOfWork() as uow:
            # Add project
            project = uow.projects.add(
                Project(name="Will Be Rolled Back", location="Test", analysis_year=2024)
            )

            # Simulate error before commit
            raise ValueError("Simulated error!")

            # This should never execute
            uow.commit()
            pytest.fail("Should not reach here")

    except ValueError:
        pass  # Expected

    # Assert - verify nothing was persisted
    with UnitOfWork() as uow:
        all_projects = uow.projects.get_all()
        assert len(all_projects) == 0, "Rollback should discard all changes"


def test_manual_rollback(db_session):
    """
    Test: Manual rollback call discards changes.
    """
    with UnitOfWork() as uow:
        # First operation
        project1 = uow.projects.add(
            Project(name="Project 1", location="City 1", analysis_year=2024)
        )

        # Manual rollback
        uow.rollback()

        # Second operation after rollback
        project2 = uow.projects.add(
            Project(name="Project 2", location="City 2", analysis_year=2024)
        )

        # Commit second operation
        uow.commit()

    # Assert - only project2 should exist
    with UnitOfWork() as uow:
        all_projects = uow.projects.get_all()
        assert len(all_projects) == 1
        assert all_projects[0].name == "Project 2"


def test_multiple_repositories_atomic(db_session):
    """
    Test: Multiple repositories in single transaction.
    """
    # Arrange
    project = Project(name="Multi-Repo Test", location="Test City", analysis_year=2024)

    zones = [
        Zone(zone_id=1, name="Zone 1", production=100, attraction=90),
        Zone(zone_id=2, name="Zone 2", production=80, attraction=110),
    ]

    od_matrix = np.array([[0, 100], [80, 0]])

    project_id = None
    matrix_id = None

    # Act
    with UnitOfWork() as uow:
        # Use project repo
        saved_project = uow.projects.add(project)

        # Add zones
        for zone in zones:
            zone.project_id = saved_project.id
            uow.zones.add(zone)

        # Save OD matrix
        matrix = uow.od_matrices.save_from_numpy(
            project_id=saved_project.id,
            matrix=od_matrix,
            matrix_type="test",
            method_used="test_method",
            parameters={},
        )

        # All or nothing
        uow.commit()

        # Capture IDs
        project_id = saved_project.id
        matrix_id = matrix.id

    # Assert - all data persisted
    with UnitOfWork() as uow:
        retrieved_project = uow.projects.get_by_id(project_id)
        assert retrieved_project is not None

        retrieved_zones = uow.zones.get_by_project(project_id)
        assert len(retrieved_zones) == 2

        retrieved_matrix = uow.od_matrices.get_by_id(matrix_id)
        assert retrieved_matrix is not None


def test_multiple_repositories_rollback(db_session):
    """
    Test: Error in one repo rolls back all repos.
    """
    try:
        with UnitOfWork() as uow:
            # Add project
            project = uow.projects.add(
                Project(name="Test Project", location="Test", analysis_year=2024)
            )

            # Add zones
            zone = Zone(
                project_id=project.id,
                zone_id=1,
                name="Zone 1",
                production=100,
                attraction=90,
            )
            uow.zones.add(zone)

            # Simulate error before commit
            raise RuntimeError("Database error simulation")

            uow.commit()

    except RuntimeError:
        pass  # Expected

    # Assert - NOTHING should be persisted
    with UnitOfWork() as uow:
        assert len(uow.projects.get_all()) == 0
        # Cannot query zones by project_id since no projects exist


def test_context_manager_protocol(db_session):
    """
    Test: Context manager properly implements protocol.
    """
    # Test __enter__ returns self
    uow = UnitOfWork()
    returned = uow.__enter__()
    assert returned is uow

    # Test __exit__ called with no exception
    uow.__exit__(None, None, None)

    # Test __exit__ called with exception (should return False)
    uow2 = UnitOfWork()
    uow2.__enter__()
    result = uow2.__exit__(ValueError, ValueError("test"), None)
    assert result is False, "__exit__ should return False to propagate exceptions"
