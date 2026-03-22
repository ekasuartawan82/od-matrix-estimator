"""
tests/database/test_validation_repository.py
Tests for validation repository functionality.
"""

import pytest
import numpy as np
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from od_matrix_app.database.base import Base
from od_matrix_app.database.models import ValidationResult, ODMatrix, Project
from od_matrix_app.repositories.validation_repository import ValidationRepository
from od_matrix_app.repositories.od_matrix_repository import ODMatrixRepository
from od_matrix_app.repositories.project_repository import ProjectRepository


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
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture
def project_with_matrix(db_session):
    """Create project and OD matrix for testing."""
    # Create project
    project = Project(name="Validation Test Project")
    db_session.add(project)
    db_session.commit()

    # Create OD matrix
    od_repo = ODMatrixRepository(db_session)
    matrix = od_repo.save_from_numpy(
        project.id, np.zeros((5, 5)), matrix_type="test", method_used="gravity"
    )
    db_session.commit()

    return project, matrix


def test_save_validation_tier_1(db_session, project_with_matrix):
    """Test saving validation with Tier 1 quality (Excellent)."""
    _, od_matrix = project_with_matrix
    repo = ValidationRepository(db_session)

    # Create validation stats for Tier 1: GEH >= 85%, R2 >= 0.90
    stats = {
        "rmse": 250.0,
        "r_squared": 0.92,
        "geh_pass_percentage": 87.5,
        "geh_avg": 2.1,
        "geh_max": 8.3,
        "percent_rmse": 15.2,
    }

    link_results = [
        {"link_id": 1, "observed": 800, "modeled": 820, "geh": 0.7, "status": "pass"},
        {"link_id": 2, "observed": 1200, "modeled": 1180, "geh": 0.6, "status": "pass"},
        # Dummy links just to have some data
    ]

    validation = repo.save_from_stats(od_matrix.id, stats, link_results)
    db_session.commit()

    assert validation.quality_tier == 1
    assert "Excellent" in validation.tier_description
    assert validation.rmse == 250.0
    assert validation.r_squared == 0.92
    assert len(validation.link_results) == len(link_results)


def test_save_validation_tier_2(db_session, project_with_matrix):
    """Test Tier 2: GEH >= 75%, R2 >= 0.85."""
    _, od_matrix = project_with_matrix
    repo = ValidationRepository(db_session)

    stats = {
        "rmse": 300.0,
        "r_squared": 0.88,  # Tier 2 compliant
        "geh_pass_percentage": 78.0,  # Tier 2 compliant
    }

    validation = repo.save_from_stats(od_matrix.id, stats, [])
    assert validation.quality_tier == 2
    assert "Good" in validation.tier_description


def test_save_validation_tier_3(db_session, project_with_matrix):
    """Test Tier 3: GEH >= 65%, R2 >= 0.75."""
    _, od_matrix = project_with_matrix
    repo = ValidationRepository(db_session)

    stats = {
        "rmse": 400.0,
        "r_squared": 0.76,
        "geh_pass_percentage": 66.0,
    }

    validation = repo.save_from_stats(od_matrix.id, stats, [])
    assert validation.quality_tier == 3
    assert "Acceptable" in validation.tier_description


def test_save_validation_tier_4(db_session, project_with_matrix):
    """Test Tier 4: Below thresholds."""
    _, od_matrix = project_with_matrix
    repo = ValidationRepository(db_session)

    stats = {
        "rmse": 500.0,
        "r_squared": 0.70,  # Fail
        "geh_pass_percentage": 60.0,  # Fail
    }

    validation = repo.save_from_stats(od_matrix.id, stats, [])
    assert validation.quality_tier == 4
    assert "Poor" in validation.tier_description


def test_tier_calculation_edge_case_high_geh_low_r2(db_session, project_with_matrix):
    """Test edge case: GEH=90% but R2=0.70 -> Should be Tier 4 (AND logic)."""
    _, od_matrix = project_with_matrix
    repo = ValidationRepository(db_session)

    stats = {
        "rmse": 500.0,
        "r_squared": 0.70,  # Fail (Requires >= 0.75 for Tier 3)
        "geh_pass_percentage": 90.0,  # Tier 1 level but R2 drags it down
        "geh_avg": 1.8,
        "geh_max": 4.5,
        "percent_rmse": 25.0,
    }

    # Even though GEH is Tier 1, R2 is below Tier 3 threshold.
    # Logic:
    # Tier 1? (90>=85 AND 0.7>=0.9) No
    # Tier 2? (90>=75 AND 0.7>=0.85) No
    # Tier 3? (90>=65 AND 0.7>=0.75) No
    # -> Tier 4

    validation = repo.save_from_stats(od_matrix.id, stats, [])

    # AND logic: Must meet BOTH criteria
    assert validation.quality_tier == 4, "High GEH + Low R2 should be Tier 4"


def test_get_by_od_matrix(db_session, project_with_matrix):
    """Test retrieving validation by OD matrix ID."""
    _, od_matrix = project_with_matrix
    repo = ValidationRepository(db_session)

    stats = {"rmse": 100, "r_squared": 0.95, "geh_pass_percentage": 95}
    repo.save_from_stats(od_matrix.id, stats, [])
    db_session.commit()

    result = repo.get_by_od_matrix(od_matrix.id)
    assert result is not None
    assert result.od_matrix_id == od_matrix.id
    assert result.rmse == 100


def test_get_by_quality_tier(db_session, project_with_matrix):
    """Test querying validations by tier."""
    proj, _ = project_with_matrix
    od_repo = ODMatrixRepository(db_session)
    repo = ValidationRepository(db_session)

    # Create 3 matrices
    m1 = od_repo.save_from_numpy(proj.id, np.zeros((2, 2)), "m1")
    m2 = od_repo.save_from_numpy(proj.id, np.zeros((2, 2)), "m2")
    m3 = od_repo.save_from_numpy(proj.id, np.zeros((2, 2)), "m3")
    db_session.commit()

    # Save validations: T1, T2, T1
    # T1
    stats1 = {"rmse": 10, "r_squared": 0.95, "geh_pass_percentage": 90}
    repo.save_from_stats(m1.id, stats1, [])

    # T2
    stats2 = {"rmse": 20, "r_squared": 0.88, "geh_pass_percentage": 80}
    repo.save_from_stats(m2.id, stats2, [])

    # T1
    stats3 = {"rmse": 30, "r_squared": 0.92, "geh_pass_percentage": 88}
    repo.save_from_stats(m3.id, stats3, [])

    db_session.commit()

    tier1_results = repo.get_by_quality_tier(1)
    assert len(tier1_results) == 2
    # Verify strict tier filtering
    tier2_results = repo.get_by_quality_tier(2)
    assert len(tier2_results) == 1
    assert tier2_results[0].od_matrix_id == m2.id


def test_get_passing_validations(db_session, project_with_matrix):
    """Test querying validations by GEH threshold."""
    proj, _ = project_with_matrix
    od_repo = ODMatrixRepository(db_session)
    repo = ValidationRepository(db_session)

    m1 = od_repo.save_from_numpy(proj.id, np.zeros((2, 2)), "m1")
    m2 = od_repo.save_from_numpy(proj.id, np.zeros((2, 2)), "m2")
    db_session.commit()

    # Pass rate 80%
    repo.save_from_stats(
        m1.id, {"rmse": 10, "r_squared": 0.9, "geh_pass_percentage": 80}, []
    )
    # Pass rate 90%
    repo.save_from_stats(
        m2.id, {"rmse": 10, "r_squared": 0.9, "geh_pass_percentage": 90}, []
    )
    db_session.commit()

    # Threshold 85%
    passing = repo.get_passing_validations(min_geh_pass=85.0)
    assert len(passing) == 1
    assert passing[0].od_matrix_id == m2.id

    # Threshold 70%
    passing_lax = repo.get_passing_validations(min_geh_pass=70.0)
    assert len(passing_lax) == 2
    # Ordered by pass pct desc?
    assert passing_lax[0].geh_pass_percentage == 90.0


def test_link_statistics(db_session, project_with_matrix):
    """Test extracting statistics from link results."""
    _, od_matrix = project_with_matrix
    repo = ValidationRepository(db_session)

    stats = {"rmse": 10, "r_squared": 0.9, "geh_pass_percentage": 50}
    links = [
        {"link_id": 1, "geh": 2.0, "status": "pass"},  # Pass
        {"link_id": 2, "geh": 6.0, "status": "caution"},  # Caution
        {"link_id": 3, "geh": 12.0, "status": "fail"},  # Fail
        {"link_id": 4, "geh": 1.0, "status": "pass"},  # Pass
    ]

    val = repo.save_from_stats(od_matrix.id, stats, links)
    db_session.commit()

    report = repo.get_link_statistics(val.id)
    assert report["total_links"] == 4
    assert report["pass_count"] == 2
    assert report["caution_count"] == 1
    assert report["fail_count"] == 1
    assert report["worst_link"]["link_id"] == 3
    assert report["worst_link"]["geh"] == 12.0
    assert report["best_link"]["link_id"] == 4  # GEH 1.0 is lowest (best)
